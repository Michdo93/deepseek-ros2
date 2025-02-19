#!/usr/bin/env python3
import subprocess
import re
import time
import requests
import json
import sys
import os

# Color codes for formatted output
COLOR_DEBUG = "\033[93m"   # Yellow for debug messages
COLOR_CMD = "\033[92m"     # Green for command output
COLOR_INFO = "\033[94m"    # Blue for informational messages
COLOR_ERROR = "\033[91m"   # Red for errors
COLOR_RESET = "\033[0m"    # Reset color formatting

# DeepSeek API configuration
DEEPSEEK_API_URL = "https://openrouter.ai/api/v1/chat/completions"
MODEL_NAME = "deepseek/deepseek-chat:free"

def print_debug(message):
    """ Prints debug messages in yellow. """
    print(f"{COLOR_DEBUG}[DEBUG] {message}{COLOR_RESET}")

def print_command(message):
    """ Prints commands in green. """
    print(f"{COLOR_CMD}[COMMAND] {message}{COLOR_RESET}")

def print_info(message):
    """ Prints informational messages in blue. """
    print(f"{COLOR_INFO}[INFO] {message}{COLOR_RESET}")

def print_error(message):
    """ Prints error messages in red. """
    print(f"{COLOR_ERROR}[ERROR] {message}{COLOR_RESET}")

def get_ros_command_from_deepseek(prompt):
    """
    Sends a request to the DeepSeek API to convert a natural language prompt into a ROS 2 command.
    Returns the generated command as a string, or None if an error occurs.
    """
    print_debug(f"Sending request to DeepSeek API with prompt: '{prompt}'")
    
    # Retrieve API key from environment variables
    api_key = os.getenv("DEEPSEEK_API_KEY")
    if not api_key:
        print_error("Missing DEEPSEEK_API_KEY environment variable")
        return None

    # Define request headers with authorization
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json"
    }

    # Define the JSON payload for the API request
    data = {
        "model": MODEL_NAME,
        "messages": [
            {"role": "system", "content": "You are a ROS 2 expert. Convert user requests into valid ROS 2 terminal commands."},
            {"role": "user", "content": (
                f"Generate a ROS 2 command that: {prompt}. "
                "Use ros2 topic pub with geometry_msgs/msg/Twist on /cmd_vel. "
                "Format as single-line command with YAML syntax for linear and angular components. "
                "Return ONLY the command without any explanations. Also, remove any $ signs and bash from the command. just ros2 topic pub..."
            )}
        ],
        "temperature": 0.3  # Lower temperature for more predictable responses
    }
    
    try:
        # Send POST request to DeepSeek API
        response = requests.post(DEEPSEEK_API_URL, headers=headers, json=data, timeout=15)
        response.raise_for_status()
        
        # Parse the response JSON
        result = response.json()
        if "choices" not in result or len(result["choices"]) == 0:
            print_error("Unexpected API response structure")
            return None
        
        # Extract the generated command from the API response
        command = result["choices"][0]["message"]["content"].strip()
        print_debug(f"Raw API response:\n{command}")
        
        # Clean up any markdown formatting
        command = command.replace("`", "").strip()
        return command if command else None

    except requests.exceptions.Timeout:
        print_error("API timeout - Check internet connection")
    except requests.exceptions.HTTPError as http_err:
        print_error(f"HTTP error: {http_err.response.status_code} - {http_err.response.text}")
    except json.JSONDecodeError:
        print_error("Failed to parse JSON response from API")
    except Exception as e:
        print_error(f"API request failed: {e}")
    
    return None

def execute_ros_command(command):
    """
    Executes a ROS 2 command in a new bash shell. The command runs for 5 seconds before being terminated.
    """
    if not command:
        print_error("No command to execute")
        return False
    
    print_debug("Cleaning up ROS command")
    command = re.sub(r'\n', ' ', command)  # Remove any newline characters
    full_command = f"source /opt/ros/humble/setup.bash && {command}"  # Ensure ROS 2 is sourced
    
    try:
        print_info("Executing ROS command for 5 seconds...")
        print_command(f"$ {command}")
        
        # Start subprocess to run the ROS command
        proc = subprocess.Popen(
            full_command,
            shell=True,
            executable="/bin/bash",
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE
        )
        
        # Countdown loop while command runs
        for remaining in range(5, 0, -1):
            print_debug(f"Running... {remaining}s remaining")
            time.sleep(1)
        
        print_debug("Terminating command execution")
        proc.terminate()
        
        # Wait for process termination
        try:
            proc.wait(timeout=3)
        except subprocess.TimeoutExpired:
            print_debug("Process did not terminate in time; killing it")
            proc.kill()
        
        return True
    
    except Exception as e:
        print_error(f"Command execution failed: {e}")
        return False

def main():
    """ Main function to handle user input, generate ROS command, and execute it. """
    try:
        # Prompt user for movement command
        user_input = input("\nEnter movement command: ").strip()
        if not user_input:
            print_error("No input provided. Exiting.")
            sys.exit(1)

        print_info(f"User input received: '{user_input}'")
        print_debug("Generating ROS command with DeepSeek...")
        
        # Get ROS command from DeepSeek API
        ros_command = get_ros_command_from_deepseek(user_input)
        
        if not ros_command:
            print_error("Failed to get response from DeepSeek")
            sys.exit(1)
        
        print_debug(f"Generated command:\n{ros_command}")
        
        # Validate and execute the generated ROS command
        if "ros2 topic pub" in ros_command:
            print_info("Valid ROS command detected")
            if execute_ros_command(ros_command):
                print_info("Command executed successfully")
            else:
                print_error("Command execution failed")
                
        else:
            print_error("Generated command is not a valid ROS cmd_vel publisher command")
    
    except KeyboardInterrupt:
        print_info("\nOperation cancelled by user")
    except Exception as e:
        print_error(f"Unexpected error in main(): {e}")

if __name__ == "__main__":
    main()
