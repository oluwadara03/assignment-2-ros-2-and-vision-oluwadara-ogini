#!/usr/bin/env python

from std_msgs.msg import String
from aisd_msgs.srv import Speak
import rclpy
from rclpy.node import Node

import wave
import struct

import sys
import glob
import os

import whisper

class WordsPublisher(Node):
    def __init__(self):
        # Initialize the ROS 2 node as 'words_publisher'
        super().__init__('words_publisher')
        # Publisher that sends recognised text on the 'words' topic
        self.publisher_ = self.create_publisher(String, 'words', 10)
        # Subscribe to 'recording' to get the path of each additional recording
        self.subscription = self.create_subscription(
            String,
            'recording',
            self.listener_callback,
            10)
        self.subscription  # prevent unused variable warning

        # Load the Whisper speech-to-text model into memory
        self.model = whisper.load_model("base")

    # Callback function when messages arrive
    def listener_callback(self, msg):
        self.get_logger().info('whisper is analysing: "%s"' % msg.data)
        # Open the audio file to get the audio frames and other audio data and read it
        audio_file = wave.open(msg.data)
        fs = audio_file.getframerate()
        audio_string = audio_file.readframes(-1)
        audio = [struct.unpack("<h", audio_string[i:i+2])[0]
                 for i in range(0, len(audio_string), 2)]

        # ROS 2 String message object to store transcribed text
        text = String()
        # Run speech-to-text and give the result to as message data
        text.data = self.mystt(fs, msg.data)
        self.get_logger().info('I heard: "%s"' % text.data)
        # Publish result to the output topic
        self.publisher_.publish(text)

    # Helper method to transcribe an audio file
    def mystt(self,fs, audio):
        # Transcribe the audio in English
        transcription = self.model.transcribe(audio,fp16=False, language='English')
        # Log raw transcription output to the ROS 2 console
        self.get_logger().info('transcribe_result is: "%s"' % transcription['text'])
        # Return the transcribed text without whitespace
        return transcription['text'].strip()

# Main function
def main(args=None):
    # Initialize ROS 2 communications
    rclpy.init(args=args)
    # Create instance of a WordsPublisher node
    words_publisher = WordsPublisher()
    # Keep the node running and listening for incoming service requests until interrupted
    rclpy.spin(words_publisher)
    words_publisher.destroy_node()
    rclpy.shutdown()

if __name__ == "__main__":
    main()
