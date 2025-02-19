#!/usr/bin/env python3
import subprocess
import re
import time
import requests
import json
import sys

# Color codes for formatted output
COLOR_DEBUG = "\033[93m"   # Yellow
COLOR_CMD = "\033[92m"     # Green
COLOR_INFO = "\033[94m"    # Blue
COLOR_ERROR = "\033[91m"   # Red
COLOR_RESET = "\033[0m"

# Ollama API configuration  
OLLAMA_API_URL = "http://localhost:11434/api/generate"
MODEL_NAME = "deepseek-r1:1.5b"  # Replace with your preferred Ollama model

def print_debug(message):
    print(f"{COLOR_DEBUG}[DEBUG] {message}{COLOR_RESET}")

def print_command(message):
    print(f"{COLOR_CMD}[COMMAND] {message}{COLOR_RESET}")

def print_info(message):
    print(f"{COLOR_INFO}[INFO] {message}{COLOR_RESET}")

def print_error(message):
    print(f"{COLOR_ERROR}[ERROR] {message}{COLOR_RESET}")

def get_ros_command_from_ollama(prompt):
    """
    Sends a request to the Ollama API to convert a user-provided
    prompt into a ROS 2 command. Returns the generated command as a string.
    """
    print_debug(f"Sending request to Ollama with prompt: '{prompt}'")

    # Define the JSON payload for the API request
    data = {
        "model": MODEL_NAME,
        "prompt": (
            f"Generate a ROS 2 command that: {prompt}. "
            "Use ros2 topic pub with geometry_msgs/msg/Twist on /cmd_vel. "
            "Format as single-line command with YAML syntax for linear and angular components. "
            "Return ONLY the command without any explanations. Also, remove any $ signs and bash from the command. "
            "Just ros2 topic pub..."
        ),
        "stream": True  # Disable streaming for simplicity
    }

    try:
        with requests.post(OLLAMA_API_URL, json=data, stream=True, timeout=300) as response:
            response.raise_for_status()
            
            command_output = ""
            print_info("Generating response... (thinking 🤔)\n")

            # Display live output from DeepSeek model thinking
            for line in response.iter_lines():
                if line:
                    try:
                        parsed = json.loads(line.decode("utf-8"))
                        chunk = parsed.get("response", "")
                        
                        if chunk.strip():
                            command_output += chunk
                            print(f"{COLOR_CMD}{chunk}{COLOR_RESET}", end="", flush=True)  # Live output
                        
                    except json.JSONDecodeError:
                        print_error("Error parsing JSON from Ollama")

            print("\n")  # Newline after completion
            return command_output.strip() if command_output else None

    except requests.exceptions.Timeout:
        print_error("Ollama API timeout - Is the server running?")
    except requests.exceptions.RequestException as req_err:
        print_error(f"Request error: {req_err}")
    except json.JSONDecodeError:
        print_error("Failed to parse JSON response from Ollama API")
    except Exception as e:
        print_error(f"Unexpected error: {e}")

    return None

def execute_ros_command(command):
    """
    Executes the provided ROS 2 command in a new bash shell, allowing it
    to run for 5 seconds before being terminated.
    """
    if not command:
        print_error("No command to execute")
        return False

    print_debug("Cleaning up ROS command")
    command = re.sub(r'\n', ' ', command)
    full_command = f"source /opt/ros/humble/setup.bash && {command}"

    try:
        print_info("Executing ROS command for 5 seconds...")
        print_command(f"$ {command}")

        proc = subprocess.Popen(
            full_command,
            shell=True,
            executable="/bin/bash",
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE
        )

        for remaining in range(5, 0, -1):
            print_debug(f"Running... {remaining}s remaining")
            time.sleep(1)

        print_debug("Terminating command execution")
        proc.terminate()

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
    try:
        user_input = input("\nEnter movement command: ").strip()
        if not user_input:
            print_error("No input provided. Exiting.")
            sys.exit(1)

        print_info(f"User input received: '{user_input}'")
        print_debug("Generating ROS command with Ollama...")

        ros_command = get_ros_command_from_ollama(user_input)

        if not ros_command:
            print_error("Failed to get response from Ollama")
            sys.exit(1)

        print_debug(f"Generated command:\n{ros_command}")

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
