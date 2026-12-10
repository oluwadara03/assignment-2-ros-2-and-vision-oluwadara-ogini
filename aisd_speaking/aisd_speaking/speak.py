import io
from gtts import gTTS
from pydub import AudioSegment
from aisd_msgs.srv import Speak

import subprocess
import rclpy
from rclpy.node import Node

# SpeakService class that inherits the Node class
class SpeakService(Node):

    # Initialize the node
    def __init__(self):
        # Initialize the 'speak' node and create service linked to speak_callback
        super().__init__('speak')
        self.srv = self.create_service(Speak, 'speak', self.speak_callback)

    # ROS 2 callback function to take a request and gives a response
    def speak_callback(self, request, response):
        with io.BytesIO() as f:
            # Convert the requested text into English speech and write it to memory
            gTTS(text=request.words, lang='en').write_to_fp(f)
            # Audio read from the start
            f.seek(0)
            # Load the MP3 audio data
            song = AudioSegment.from_file(f, format="mp3")
            # Playing the audio segment through the computer speakers, and return the response
            song.export("/tmp/tts_output.wav", format="wav")
            subprocess.run(["aplay", "-q", "/tmp/tts_output.wav"], check=True)
            response.response = "OK"
            return response

# Main function
def main(args=None):
    # Initialize ROS 2 communications
    rclpy.init(args=args)
    # Create instance of a SpeakService node
    speak_service = SpeakService()
    # Keep the node running and listening for incoming service requests until interrupted
    rclpy.spin(speak_service)
    rclpy.shutdown()


if __name__ == '__main__':
    main()
