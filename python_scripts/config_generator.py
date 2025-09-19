# python_scripts/config_generator.py 

import os
import numpy as np
import pandas as pd
from lxml import etree as ET
from pyDOE import lhs 
import shutil

def generate_lhs_samples(
    parameter_ranges: dict,
    num_samples: int
) -> pd.DataFrame:
    """
    Generates Latin Hypercube Samples for specified parameters.

    Args:
        parameter_ranges (dict): A dictionary where keys are parameter paths (XPath-like)
                                 and values are [min, max] ranges for sampling.
        num_samples (int): Number of LHS samples to generate.

    Returns:
        pd.DataFrame: A DataFrame where columns are parameter names and rows are LHS samples.
    """
    param_names = list(parameter_ranges.keys())
    bounds = np.array([parameter_ranges[p] for p in param_names])
    l_bounds = bounds[:, 0]
    u_bounds = bounds[:, 1]

    if num_samples > 0:
        lhs_samples_normalized = lhs(len(param_names), samples=num_samples)
        lhs_samples_scaled = l_bounds + lhs_samples_normalized * (u_bounds - l_bounds)
    else:
        lhs_samples_scaled = np.array([(l + u) / 2 for l, u in bounds ]).reshape(1, -1)

    lhs_df = pd.DataFrame(lhs_samples_scaled, columns=param_names)
    lhs_df.insert(0, 'param_set_id', range(len(lhs_df))) # Changed to param_set_id
    return lhs_df

def write_physicell_configs(
    lhs_df: pd.DataFrame,
    base_xml_path: str,
    base_rules_csv_path: str,
    initial_cells_dir: str, # New: Directory containing initial cell position CSVs
    initial_cell_position_files: list, # New: List of specific cell position filenames
    output_base_dir: str,
    overwrite_output: bool = True
) -> pd.DataFrame:
    """
    Writes PhysiCell XML configuration files and cell rules CSVs to disk
    based on a DataFrame of parameter combinations and a list of initial cell position files.
    Each unique combination of parameter set and initial cell file will be a distinct simulation.

    Args:
        lhs_df (pd.DataFrame): DataFrame containing parameter combinations (from generate_lhs_samples).
        base_xml_path (str): Path to the base PhysiCell_settings.xml file.
        base_rules_csv_path (str): Path to the base cell_rules.csv file.
        initial_cells_dir (str): Directory containing the initial cell position CSV files.
        initial_cell_position_files (list): List of filenames (e.g., ['cells0.csv', 'cells1.csv'])
                                            within `initial_cells_dir` to be used.
        output_base_dir (str): Base directory where simulation-specific config folders will be created.
        overwrite_output (bool): If True, overwrites existing simulation output directories.

    Returns:
        pd.DataFrame: A DataFrame with combined parameter sets, initial cell files,
                      and their corresponding 'simulation_id', 'output_path', and 'status'.
    """
    output_info = []
    global_sim_id = 0 # Unique ID for each parameter set + initial condition combination

    # Load base CSV rules once
    base_rules_df = pd.read_csv(base_rules_csv_path, header=None,
                                names=['cell_type', 'signal', 'effect', 'behavior', 'base', 'half_max', 'hill_power', 'applies_to_dead'])

    for param_set_idx, param_row in lhs_df.iterrows():
        for cell_file_idx, cell_filename in enumerate(initial_cell_position_files):
            sim_id = global_sim_id # This is the unique ID for this specific simulation
            global_sim_id += 1 # Increment for the next unique simulation

            # Construct unique subfolder name
            # Format: run_PARAMSET_ID_CELLFILE_INDEX
            cell_file_base_name = os.path.splitext(cell_filename)[0]
            sim_output_subfolder = os.path.join(output_base_dir, f"run_{int(param_row['param_set_id']):04d}_{cell_file_base_name}")
            
            sim_status = 'written' # Default status

            if os.path.exists(sim_output_subfolder):
                if overwrite_output:
                    shutil.rmtree(sim_output_subfolder)
                    # print(f"Overwriting existing simulation folder: {sim_output_subfolder}")
                else:
                    print(f"Skipping existing simulation folder: {sim_output_subfolder} (overwrite_output=False)")
                    sim_status = 'skipped'
                    # Store info for this skipped simulation
                    current_output_row = param_row.drop('param_set_id').to_dict()
                    current_output_row.update({
                        'simulation_id': sim_id,
                        'param_set_id': param_row['param_set_id'], # Keep original param_set_id
                        'initial_cell_file': cell_filename,
                        'output_path': sim_output_subfolder,
                        'status': sim_status
                    })
                    output_info.append(current_output_row)
                    continue # Skip to next initial cell file
            
            os.makedirs(sim_output_subfolder, exist_ok=True)
            
            # Create a deep copy for each simulation by re-parsing the base XML
            parser = ET.XMLParser(remove_blank_text=True) 
            xml_tree_for_run = ET.parse(base_xml_path, parser)
            xml_root_for_run = xml_tree_for_run.getroot()

            # --- Update XML for this specific simulation ---
            # 1. Update output folder
            output_folder_element = xml_root_for_run.xpath('./save/folder')
            if output_folder_element:
                output_folder_element[0].text = os.path.abspath(sim_output_subfolder)

            # 2. Update random seed
            random_seed_element = xml_root_for_run.xpath('./options/random_seed')
            if random_seed_element:
                random_seed_element[0].text = str(sim_id) 
            
            # 3. Update initial cell positions
            initial_positions_element = xml_root_for_run.xpath('./initial_conditions/cell_positions')
            if initial_positions_element:
                initial_positions_element[0].set('enabled', 'true') # Enable initial positions
                
                # Copy the initial cell file to the simulation-specific config directory
                # PhysiCell looks for the file relative to its current working directory (run_dir)
                src_cell_file_path = os.path.join(initial_cells_dir, cell_filename)
                dest_cell_file_path = os.path.join(sim_output_subfolder, cell_filename)
                shutil.copy(src_cell_file_path, dest_cell_file_path)
                
                # Update filename element in XML to point to the local copy
                filename_element = initial_positions_element[0].xpath('./filename')
                if filename_element:
                    filename_element[0].text = cell_filename # Just the filename, as it's in the same dir
                folder_element = initial_positions_element[0].xpath('./folder')
                if folder_element:
                    folder_element[0].text = './' # Relative to the run directory
            else:
                print(f"Warning: Could not find <initial_conditions/cell_positions> in XML for sim {sim_id}. Skipping initial cell file setting.")

            # 4. Apply parameter variations from LHS DataFrame
            current_rules_df = base_rules_df.copy() # Fresh copy for each unique simulation

            for param_name, param_value in param_row.drop('param_set_id').items(): 
                if '::' in param_name: # This is a CSV parameter
                    parts = param_name.split('::')
                    cell_type = parts[1]
                    signal = parts[2]
                    effect = parts[3]
                    behavior = parts[4]
                    param_name_in_csv = parts[5]

                    match_index = current_rules_df[
                        (current_rules_df['cell_type'] == cell_type) &
                        (current_rules_df['signal'] == signal) &
                        (current_rules_df['effect'] == effect) &
                        (current_rules_df['behavior'] == behavior)
                    ].index

                    if not match_index.empty:
                        current_rules_df.loc[match_index, param_name_in_csv] = param_value
                    else:
                        print(f"Warning: Could not find CSV rule for {param_name} in sim {sim_id}. Skipping.")

                else: # This is an XML parameter
                    elements = xml_root_for_run.xpath(param_name)
                    
                    if elements:
                        element = elements[0]
                        if element.tag == 'rate': 
                            element.text = str(param_value)
                        elif element.tag in ['number_of_tumor', 'number_of_M0_macrophage']: 
                            element.text = str(int(param_value)) 
                        elif 'enabled' in element.attrib: 
                            element.set('enabled', 'true' if param_value > 0.5 else 'false') 
                        else: 
                            element.text = str(param_value)
                    else:
                        print(f"Warning: Could not find XML element for {param_name} in sim {sim_id} using XPath. Skipping.")
            
            # 5. Save the modified XML file
            new_xml_path = os.path.join(sim_output_subfolder, os.path.basename(base_xml_path))
            xml_tree_for_run.write(new_xml_path, encoding="utf-8", xml_declaration=True, pretty_print=True)

            # 6. Save the modified CSV rules file
            new_rules_csv_path = os.path.join(sim_output_subfolder, os.path.basename(base_rules_csv_path))
            current_rules_df.to_csv(new_rules_csv_path, header=False, index=False)
            
            # 7. Update the XML ruleset to point to the *local* (per-run) cell_rules.csv
            ruleset_filename_element = xml_root_for_run.xpath('./cell_rules/rulesets/ruleset/filename')
            if ruleset_filename_element:
                ruleset_filename_element[0].text = os.path.basename(new_rules_csv_path) 
                
            ruleset_folder_element = xml_root_for_run.xpath('./cell_rules/rulesets/ruleset/folder')
            if ruleset_folder_element:
                ruleset_folder_element[0].text = './' 

            # Store info for this newly written simulation
            current_output_row = param_row.drop('param_set_id', errors='ignore').to_dict() # Exclude the original param_set_id from the new row
            current_output_row.update({
                'simulation_id': sim_id,
                'param_set_id': param_row['param_set_id'], # Keep original param_set_id for reference
                'initial_cell_file': cell_filename,
                'output_path': sim_output_subfolder,
                'status': sim_status
            })
            output_info.append(current_output_row)

    return pd.DataFrame(output_info)


if __name__ == "__main__":
    # Example Usage:
    base_physicell_dir = os.path.join('..', 'PhysiCell_models', 'PhysiCell')
    base_xml = os.path.join(base_physicell_dir, 'config', 'PhysiCell_settings.xml')
    base_rules_csv = os.path.join(base_physicell_dir, 'config', 'cell_rules.csv')
    initial_cells_source_dir = os.path.join('..', 'data', 'initial_cells') # New: Source directory for initial cells
    initial_cell_files = ['cells0.csv', 'cells1.csv'] # New: Specific initial cell files
    output_configs_base_dir = os.path.join('..', 'data', 'parameter_configs')

    param_ranges = {
        '//cell_definition[@name="tumor"]/phenotype/secretion/substrate[@name="oxygen"]/uptake_rate': [5.0, 15.0],
        'cell_rules.csv::tumor::oxygen::increases::cycle entry::half_max': [15.0, 30.0],
        '//cell_definition[@name="M1 macrophage"]/phenotype/secretion/substrate[@name="IFN-gamma"]/secretion_rate': [5.0, 20.0],
    }
    num_param_sets = 2 # Number of LHS parameter combinations

    # Ensure initial_cells_source_dir exists and has the files
    os.makedirs(initial_cells_source_dir, exist_ok=True)
    for f in initial_cell_files:
        if not os.path.exists(os.path.join(initial_cells_source_dir, f)):
            # Create dummy files for testing if they don't exist
            with open(os.path.join(initial_cells_source_dir, f), 'w') as dummy_file:
                dummy_file.write("cell_id,x,y,z,cell_type\n")
                dummy_file.write(f"0,0,0,0,tumor_{os.path.splitext(f)[0][-1]}\n")
            print(f"Created dummy file: {f}")


    print(f"Generating {num_param_sets} LHS samples...")
    lhs_data = generate_lhs_samples(param_ranges, num_param_sets)
    print("LHS Samples Generated:")
    print(lhs_data)

    print(f"\nWriting config files to {output_configs_base_dir} for {len(initial_cell_files)} initial cell files each...")
    output_dir_for_this_run = os.path.join(output_configs_base_dir, f"runs_{num_param_sets}_samples")
    final_df = write_physicell_configs(
        lhs_data, 
        base_xml, 
        base_rules_csv, 
        initial_cells_source_dir, 
        initial_cell_files, 
        output_dir_for_this_run, 
        overwrite_output=True
    )
    print("Config files written.")
    print(final_df)
    
    # Example verification
    if not final_df.empty and 'output_path' in final_df.columns:
        first_sim_path = final_df.loc[0, 'output_path']
        print(f"\nVerify files in: {first_sim_path}")
        print(f"XML exists: {os.path.exists(os.path.join(first_sim_path, 'PhysiCell_settings.xml'))}")
        print(f"CSV rules exists: {os.path.exists(os.path.join(first_sim_path, 'cell_rules.csv'))}")
        print(f"Initial cells file exists: {os.path.exists(os.path.join(first_sim_path, final_df.loc[0, 'initial_cell_file']))}")