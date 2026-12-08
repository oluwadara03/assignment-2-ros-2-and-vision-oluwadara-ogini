#!/usr/bin/env python

from std_msgs.msg import String
from aisd_msgs.srv import Speak
import rclpy
from rclpy.node import Node

class SpeakClient(Node):
    def __init__(self):
        # Initialize the ROS 2 node as 'speak_client'
        super().__init__('speak_client')
        # Client for the 'speak' service
        self.cli = self.create_client(Speak, 'speak')
        # Wait until the speak node is running
        while not self.cli.wait_for_service(timeout_sec=1.0):
            self.get_logger().info('service not available, waiting again...')
        # Subscribe to 'words'
        self.subscription = self.create_subscription(
            String,
            'words',
            self.listener_callback,
            10)
        self.subscription  # prevent unused variable warning

    # Runs every time recognised words arrive
    def listener_callback(self, msg):
        # Remove extra whitespace around the text
        text = msg.data.strip()
        # Ignore empty text, and text that starts with 'I heard'
        if not text or text.lower().startswith('i heard'):
            return
        self.get_logger().info('I heard tgk: "%s"' % text)
        # Build a request that asks the speak service to say the words back
        req = Speak.Request()
        req.words = 'I heard: "%s"' % text
        # Send the request without blocking; response_callback runs when the reply arrives
        future = self.cli.call_async(req)
        future.add_done_callback(self.response_callback)

    # Runs when the speak service replies
    def response_callback(self, future):
        # Log the reply, or log an error if the service call failed
        try:
            self.get_logger().info('I got tgk: "%s"' % future.result().response)
        except Exception as e:
            self.get_logger().error('speak service call failed: %s' % e)

def main(args=None):

    rclpy.init(args=args)
    speak_client = SpeakClient()
    rclpy.spin(speak_client)
    speak_client.destroy_node()
    rclpy.shutdown()

if __name__ == "__main__":
    main()
