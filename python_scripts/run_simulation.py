# python_scripts/run_simulation.py

import subprocess
import os
import time

def run_physicell_simulation(
    physicell_executable_path: str,
    config_xml_path: str,
    output_dir: str
) -> bool:
    """
    Runs a single PhysiCell simulation using the specified executable and config.

    Args:
        physicell_executable_path (str): Path to the compiled PhysiCell executable.
        config_xml_path (str): Path to the PhysiCell_settings.xml for this run.
        output_dir (str): The specific output directory for this simulation (should match XML).

    Returns:
        bool: True if the simulation ran successfully, False otherwise.
    """
    print(f"Starting simulation with config: {config_xml_path}")
    print(f"Output will be saved to: {output_dir}")

    # Ensure the PhysiCell executable is in the current working directory for the subprocess call
    # Or, adjust the command to point to the executable relative to config_xml_path
    
    # For simplicity, assume the executable is in a known location relative to the config
    # The PhysiCell_settings.xml needs to be in the same directory as the rules.csv for the grammar to work.
    # So, we expect config_xml_path to be inside a run_XXXX directory.
    
    # Navigate to the directory containing the config_xml_path and cell_rules.csv
    run_dir = os.path.dirname(config_xml_path)
    
    # The actual PhysiCell executable is usually located in the PhysiCell_models/PhysiCell/ directory
    # We need to provide its absolute path or a relative path from `run_dir`
    
    # Assuming physicell_executable_path is the absolute path to the compiled executable
    command = [physicell_executable_path, config_xml_path]
    
    start_time = time.time()
    try:
        # We run the command from the directory where the config_xml_path resides
        result = subprocess.run(command, cwd=run_dir, capture_output=True, text=True, check=True)
        end_time = time.time()
        print(f"Simulation completed successfully in {end_time - start_time:.2f} seconds.")
        # print("PhysiCell Output:\n", result.stdout) # Uncomment for detailed output
        return True
    except subprocess.CalledProcessError as e:
        end_time = time.time()
        print(f"Simulation FAILED in {end_time - start_time:.2f} seconds with error code {e.returncode}.")
        print("PhysiCell Error Output:\n", e.stderr)
        return False
    except FileNotFoundError:
        print(f"Error: PhysiCell executable not found at {physicell_executable_path}")
        return False
    except Exception as e:
        print(f"An unexpected error occurred: {e}")
        return False

if __name__ == "__main__":
    # Example Usage:
    # Adjust paths based on your project structure
    # Make sure you have compiled PhysiCell. The executable is typically named 'main'
    physicell_exe = os.path.abspath(os.path.join('..', 'PhysiCell_models', 'PhysiCell', 'mac_version')) # Adjust 'main' to your executable name/path
    
    # Use a dummy config from a generated run for testing
    # You would typically get this from the output of config_generator.py
    test_run_dir = os.path.abspath(os.path.join('..', 'data', 'parameter_configs', 'run_0000'))
    test_config_xml = os.path.join(test_run_dir, 'PhysiCell_settings.xml')
    
    # Ensure the test directory and config exist for this example to run
    if not os.path.exists(test_config_xml):
        print(f"Test config not found: {test_config_xml}. Please run config_generator.py first.")
    elif not os.path.exists(physicell_exe):
        print(f"PhysiCell executable not found: {physicell_exe}. Please compile PhysiCell first.")
    else:
        success = run_physicell_simulation(physicell_exe, test_config_xml, test_run_dir)
        print(f"Simulation test successful: {success}")