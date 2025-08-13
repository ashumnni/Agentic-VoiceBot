import os
import time
import shutil
import subprocess
import assemblyai as aai

# Try to import the generate/stream API; if not available, fall back to ElevenLabs client.
try:
    from elevenlabs import generate, stream
    ELEVENLIBS_HAS_GENERATE = True
except Exception:
    from elevenlabs import ElevenLabs
    ELEVENLIBS_HAS_GENERATE = False

from groq import Groq


class AI_Assistant:
    def __init__(self):
        # AssemblyAI API key (kept for compatibility; not used for text input mode)
        aai.settings.api_key = ""

        # Groq client using LLaMA 3 model
        self.groq_client = Groq(
            api_key=os.getenv("")
        )

        # ElevenLabs API key (used for TTS)
        self.elevenlabs_api_key = ""

        # If we couldn't import generate/stream earlier, create a client
        if not ELEVENLIBS_HAS_GENERATE:
            try:
                self.eleven_client = ElevenLabs(api_key=self.elevenlabs_api_key)
            except Exception:
                self.eleven_client = None

        self.transcriber = None  # unused in text mode, kept for compatibility

        # Conversation history for LLaMA 3
        self.full_transcript = [
            {"role": "system", "content": "You are a automated voice assistant for a financial company, the emi date is of 12 august.You remind customers about upcoming or overdue EMI payments, assist with payment processing through digital channels, answer common queries about their loans, and provide options for further assistance or support. If the customer becomes ready to pay then tell them that payment link has been sent through sms. Through link you could pay thorough different payment channels. And also inform them once the payment is successful and verified we will send you the confirmation mail and sms. Be resourceful and efficient."},
        ]

    ###### Step 2: Typed input (no microphone required) ######
    def start_transcription(self):
        """
        In text-mode version, it opens a REPL loop and accepts typed replies,
        then sends them to LLaMA 3 and plays/generated TTS.
        """
        print("=== Text mode started (no microphone) ===")
        print("Type your input and press Enter. Type 'exit' or 'quit' to end.\n")

        try:
            while True:
                user_text = input("You: ").strip()
                if not user_text:
                    continue

                if user_text.lower() in ("exit", "quit", "stop"):
                    print("Exiting text session.")
                    break

                class _F:
                    def __init__(self, t): self.text = t

                fake_transcript = _F(user_text)
                self.generate_ai_response_from_text(fake_transcript)

        except KeyboardInterrupt:
            print("\nSession interrupted by user.")
        except Exception as e:
            print("Error in text session:", e)

    def stop_transcription(self):
        self.transcriber = None

    ###### Step 3: Pass typed input to LLaMA 3 ######
    def generate_ai_response_from_text(self, transcript):
        self.full_transcript.append({"role": "user", "content": transcript.text})
        print(f"\nCustomer: {transcript.text}")

        try:
            response = self.groq_client.chat.completions.create(
                model="llama3-8b-8192",
                messages=self.full_transcript
            )
            ai_response = response.choices[0].message.content
        except Exception as e:
            print(f"Error calling Groq API: {e}")
            return

        self.generate_audio(ai_response)

    ###### Step 4: Generate audio with ElevenLabs ######
    def generate_audio(self, text):
        self.full_transcript.append({"role": "assistant", "content": text})
        print(f"\nAI Receptionist: {text}\n")

        if ELEVENLIBS_HAS_GENERATE:
            try:
                audio_stream = generate(
                    api_key=self.elevenlabs_api_key,
                    text=text,
                    voice="Aria",
                    stream=True
                )
                stream(audio_stream)
                return
            except Exception as e:
                print(f"Error using elevenlabs.generate/stream: {e} — falling back to client if available.")

        if not ELEVENLIBS_HAS_GENERATE and getattr(self, "eleven_client", None):
            try:
                audio_obj = self.eleven_client.text_to_speech(text=text, voice="Aria")

                audio_bytes = None
                if isinstance(audio_obj, (bytes, bytearray)):
                    audio_bytes = bytes(audio_obj)
                elif hasattr(audio_obj, "read"):
                    audio_bytes = audio_obj.read()
                elif hasattr(audio_obj, "content"):
                    audio_bytes = audio_obj.content
                elif hasattr(audio_obj, "raw"):
                    audio_bytes = audio_obj.raw

                if not audio_bytes:
                    print("Couldn't extract raw audio bytes from ElevenLabs client response.")
                else:
                    filename = "eleven_response.mp3"
                    with open(filename, "wb") as fh:
                        fh.write(audio_bytes)
                    print(f"Audio saved to {filename}")

                    player_cmd = None
                    for cmd in ("mpv", "ffplay", "mpg123", "aplay", "vlc"):
                        if shutil.which(cmd):
                            player_cmd = cmd
                            break

                    if player_cmd:
                        try:
                            if player_cmd == "ffplay":
                                subprocess.run([player_cmd, "-nodisp", "-autoexit", filename], check=False)
                            else:
                                subprocess.run([player_cmd, filename], check=False)
                        except Exception as e:
                            print(f"Failed to play with {player_cmd}: {e}. File is at {filename}")
                    else:
                        print(f"No playback tool found. Audio file: {filename}")
                    return

            except Exception as e:
                print("ElevenLabs client fallback failed:", e)

        print("Audio generation failed. See AI text above.")


if __name__ == "__main__":
    greeting = "This is EMI Compnay. My name is Sandy, We are calling to remind you about your  EMI payment for your loan due soon. If you would like to make your payment now or have any questions about your loan, please stay on the line and I will assist you.?"
    ai_assistant = AI_Assistant()
    ai_assistant.generate_audio(greeting)
    ai_assistant.start_transcription()

