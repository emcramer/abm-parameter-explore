import marimo

__generated_with = "0.16.0"
app = marimo.App(width="medium")


@app.cell
def _():
    import sys
    import os

    # Add the project root directory to Python's path
    # Assuming the notebook is in tnbc-modeling/notebooks/
    # and the project root is tnbc-modeling/
    project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
    if project_root not in sys.path:
        sys.path.insert(0, project_root)

    import marimo as mo
    import os
    import numpy as np
    import pandas as pd
    import subprocess
    import time
    #import xml.etree.ElementTree as ET
    #from lxml import etree as ET
    import shutil
    import pathlib
    return mo, os, pd, project_root


@app.cell
def _():
    # Import local utility scripts
    from python_scripts.config_generator import generate_lhs_samples, write_physicell_configs
    from python_scripts.run_simulation import run_physicell_simulation
    from python_scripts.data_processor import process_simulation_output
    from python_scripts.sensitivity_analysis import define_salib_problem, run_sobol_analysis
    return (
        define_salib_problem,
        generate_lhs_samples,
        process_simulation_output,
        run_physicell_simulation,
        write_physicell_configs,
    )


@app.cell
def _(project_root):
    project_root
    return


@app.cell
def _(os, project_root):
    # --- Configuration ---
    # Adjust these paths based on your project directory structure
    PHYSICELL_MODELS_DIR = os.path.abspath(os.path.join(project_root, 'PhysiCell_models', 'PhysiCell'))
    PHYSICELL_EXECUTABLE = os.path.join(PHYSICELL_MODELS_DIR, 'project') # name of the physicell executable for the project
    BASE_XML_PATH = os.path.join(PHYSICELL_MODELS_DIR, 'config', 'PhysiCell_settings.xml')
    BASE_RULES_CSV_PATH = os.path.join(PHYSICELL_MODELS_DIR, 'config', 'cell_rules.csv')
    OUTPUT_BASE_DIR = os.path.abspath(os.path.join(project_root, 'data', 'parameter_configs'))
    QOIS_CSV_PATH = os.path.abspath(os.path.join('..', 'results', 'tables', 'qois_results.csv'))
    INITIAL_CELLS_SOURCE_DIR = os.path.abspath(os.path.join(project_root, 'data', 'initial_cells'))

    # Create results directory if it doesn't exist
    os.makedirs(os.path.dirname(QOIS_CSV_PATH), exist_ok=True)
    return (
        BASE_RULES_CSV_PATH,
        BASE_XML_PATH,
        INITIAL_CELLS_SOURCE_DIR,
        OUTPUT_BASE_DIR,
        PHYSICELL_EXECUTABLE,
        QOIS_CSV_PATH,
    )


@app.cell
def _():
    # --- Define Parameter Ranges for LHS ---
    # This is where you define the parameters to vary and their min/max values.
    # Format: {'XPath_or_CSV_path::param_name': [min_value, max_value]}
    # For CSV rules, the path is 'cell_rules.csv::cell_type::signal::effect::behavior::param_name_in_csv'
    # For XML elements, it's a standard XPath.
    PARAMETER_RANGES = {
        '//cell_definition[@name="tumor"]/phenotype/secretion/substrate[@name="oxygen"]/uptake_rate': [5.0, 15.0],
        'cell_rules.csv::tumor::oxygen::increases::cycle entry::half_max': [15.0, 30.0],
        '//cell_definition[@name="M1 macrophage"]/phenotype/secretion/substrate[@name="IFN-gamma"]/secretion_rate': [5.0, 20.0],
        'cell_rules.csv::M1 macrophage::oxygen::decreases::transform to M2 macrophage::half_max': [2.0, 8.0],
        '//cell_definition[@name="CD8 T cell"]/phenotype/motility/speed': [0.5, 2.0],
        'cell_rules.csv::CD8 T cell::IL-10::decreases::attack tumor::base': [0.0, 0.1]
    }
    return (PARAMETER_RANGES,)


@app.cell(hide_code=True)
def _(
    BASE_RULES_CSV_PATH,
    BASE_XML_PATH,
    INITIAL_CELLS_SOURCE_DIR,
    OUTPUT_BASE_DIR,
    PHYSICELL_EXECUTABLE,
    QOIS_CSV_PATH,
    mo,
    os,
):
    num_param_sets_slider = mo.ui.slider(1, 20, value=5, label="Number of LHS Parameter Sets", show_value=True)

    # Dynamically list available initial cell files
    available_initial_cell_files = [f for f in os.listdir(INITIAL_CELLS_SOURCE_DIR) if f.endswith('.csv')]
    if not available_initial_cell_files:
        print(f"Warning: No .csv files found in {INITIAL_CELLS_SOURCE_DIR}. Please add your initial cell position files.")

    initial_cell_files_multiselect = mo.ui.multiselect(
        available_initial_cell_files,
        value=available_initial_cell_files, # Select all by default
        label="Select Initial Cell Position Files"
    )
    overwrite_output_checkbox = mo.ui.checkbox(True, label="Overwrite existing output directories?")


    mo.md(
        f"""
        # PhysiCell Parameter Exploration and UQ Workflow

        This notebook orchestrates PhysiCell simulations using Python for parameter space exploration,
        simulation execution, and initial data processing.

        **Configuration:**  
        - PhysiCell Executable: `{PHYSICELL_EXECUTABLE}`  
        - Base XML: `{BASE_XML_PATH}`  
        - Base Rules CSV: `{BASE_RULES_CSV_PATH}`  
        - Initial Cell Files Directory: `{INITIAL_CELLS_SOURCE_DIR}`  
        - Output Base Directory: `{OUTPUT_BASE_DIR}`  
        - QoIs Output CSV: `{QOIS_CSV_PATH}`  

        ---

        ### Step 1: Define Simulation Parameters

        Adjust the number of LHS parameter sets, select initial cell position files, and choose
        whether to overwrite previous outputs.

        {num_param_sets_slider}
        {initial_cell_files_multiselect}
        {overwrite_output_checkbox}

        The following parameters will be varied across their defined ranges in each LHS parameter set:
        """
    )
    return (
        initial_cell_files_multiselect,
        num_param_sets_slider,
        overwrite_output_checkbox,
    )


@app.cell
def _(PARAMETER_RANGES, mo, pd):
    # Display parameter ranges in a readable format
    param_ranges_df = pd.DataFrame([
        {'Parameter Path': k, 'Min Value': v[0], 'Max Value': v[1]} 
        for k, v in PARAMETER_RANGES.items()
    ])
    mo.ui.table(param_ranges_df, page_size=5)
    return


@app.cell
def _(PARAMETER_RANGES, generate_lhs_samples, mo, num_param_sets_slider):
    def generate_lhs_action(_):
        print(f"Generating {num_param_sets_slider.value} LHS parameter combinations...")
        lhs_samples_df = generate_lhs_samples(PARAMETER_RANGES, num_param_sets_slider.value)
        print("LHS Parameter Combinations Generated.")
        return lhs_samples_df

    mo.md(
        f"""
        ### Step 2a: Generate Parameter Combinations (LHS)

        Click the button below to generate {num_param_sets_slider.value} unique parameter combinations
        using Latin Hypercube Sampling. These combinations will be displayed below but **not yet written to disk**.
        """
    )
    generate_lhs_button = mo.ui.button(label="Generate LHS Combinations", on_click=generate_lhs_action)
    mo.as_html(generate_lhs_button)
    return (generate_lhs_button,)


@app.cell
def _(generate_lhs_button, mo, pd):
    lhs_output_df = mo.ui.table(generate_lhs_button.value if generate_lhs_button.value is not None else pd.DataFrame(),
                                label="Generated LHS Parameters", page_size=5)

    mo.as_html(lhs_output_df)
    return


@app.cell
def _(
    BASE_RULES_CSV_PATH,
    BASE_XML_PATH,
    INITIAL_CELLS_SOURCE_DIR,
    OUTPUT_BASE_DIR,
    generate_lhs_button,
    initial_cell_files_multiselect,
    mo,
    num_param_sets_slider,
    os,
    overwrite_output_checkbox,
    write_physicell_configs,
):
    # --- Step 2b: Write Configuration Files to Disk ---
    def write_configs_action(_):
        if generate_lhs_button.value is None or generate_lhs_button.value.empty:
            print("Please generate LHS combinations first in Step 2a.")
            return None

        if not initial_cell_files_multiselect.value:
            print("Please select at least one initial cell position file.")
            return None

        output_dir_for_this_batch = os.path.join(OUTPUT_BASE_DIR, f"runs_{num_param_sets_slider.value}_LHS_samples")
        print(f"Writing config files to disk in: {output_dir_for_this_batch}")

        # Pass the selected initial_cell_files_multiselect.value
        configs_written_df = write_physicell_configs(
            generate_lhs_button.value, 
            BASE_XML_PATH, 
            BASE_RULES_CSV_PATH, 
            INITIAL_CELLS_SOURCE_DIR, # Pass new argument
            initial_cell_files_multiselect.value, # Pass new argument
            output_dir_for_this_batch, 
            overwrite_output_checkbox.value
        )

        print(f"Configuration files written to disk for {len(configs_written_df)} unique simulations.")
        return configs_written_df

    mo.md(
        f"""
        ### Step 2b: Write Configuration Files to Disk

        Once you are satisfied with the generated LHS combinations (Step 2a) and selected initial cell files (Step 1),
        click the button below to write the individual `PhysiCell_settings.xml`, `cell_rules.csv`, and
        the specified initial cell position CSV files for each unique simulation to subfolders within `{OUTPUT_BASE_DIR}`.
        """
    )
    write_configs_button = mo.ui.button(label="Write Config Files to Disk", on_click=write_configs_action)
    mo.as_html(write_configs_button)
    return (write_configs_button,)


@app.cell
def _(
    BASE_XML_PATH,
    PHYSICELL_EXECUTABLE,
    QOIS_CSV_PATH,
    mo,
    os,
    pd,
    process_simulation_output,
    run_physicell_simulation,
    write_configs_button,
):
    def run_simulations_action(_):
        # Ensure configs have been written to disk before attempting to run
        if write_configs_button.value is None or write_configs_button.value.empty:
            print("Please write configuration files to disk first in Step 2b.")
            return None

        results = []
        # Filter for simulations that were actually written, to avoid trying to run skipped ones
        configs_to_run = write_configs_button.value[write_configs_button.value['status'] == 'written'] 
        total_sims_to_run = len(configs_to_run)
    
        if total_sims_to_run == 0:
            print("No configurations were written to run. Check overwrite_output checkbox or initial cell files.")
            return pd.DataFrame() # Return empty DataFrame

        print(f"Running {total_sims_to_run} unique simulations...")

        for index, row in configs_to_run.iterrows():
            sim_id = row['simulation_id']
            param_set_id = row['param_set_id']
            initial_cell_file = row['initial_cell_file']
            sim_output_path = row['output_path']
        
            # The config XML for this run is located in its specific output_path
            config_xml_for_run = os.path.join(sim_output_path, os.path.basename(BASE_XML_PATH))
        
            print(f"[{index + 1}/{total_sims_to_run}] Sim ID {sim_id} (Param Set {param_set_id}, Init File {initial_cell_file}): Running...")
        
            success = run_physicell_simulation(PHYSICELL_EXECUTABLE, config_xml_for_run, sim_output_path)
        
            # Process output (currently just records success)
            qois = process_simulation_output(sim_output_path, sim_id, success)
            qois['param_set_id'] = param_set_id # Add for easier linking later
            qois['initial_cell_file'] = initial_cell_file # Add for easier linking later
            results.append(qois)
    
        results_df = pd.DataFrame(results)
        print("All relevant simulations attempted.")
        print(f"{results_df['simulation_successful'].sum()} / {total_sims_to_run} simulations successful.")
    
        # Save QoIs to CSV
        results_df.to_csv(QOIS_CSV_PATH, index=False)
        print(f"QoIs saved to {QOIS_CSV_PATH}")
    
        return results_df

    mo.md(
        f"""
        ### Step 3: Run PhysiCell Simulations

        Once configuration files are written (Step 2b), click the button below to execute
        each PhysiCell simulation. This will iterate through all configurations that were
        successfully written to disk, each representing a unique parameter set and initial condition combination.
        """
    )
    run_sims_button = mo.ui.button(label="Run All Simulations", on_click=run_simulations_action)
    mo.as_html(run_sims_button)
    return run_sims_button, run_simulations_action


@app.cell
def _(mo, run_sims_button):
    # Display simulation results (QoIs) if simulations were run
    if run_sims_button.value is not None:
        mo.md("#### Simulation Results (QoIs):")
        mo.ui.table(run_sims_button.value, page_size=5)
    else:
        mo.md("Run simulations first to see the results.")
    return


@app.cell
def _(PARAMETER_RANGES, define_salib_problem, mo, run_simulations_action):
    # --- Step 4: Sensitivity Analysis (Setup Only for now) ---
    mo.md(
        f"""
        ### Step 4: Sensitivity Analysis (SALib Problem Definition)

        This section defines the problem for Sensitivity Analysis using `SALib`.
        The actual computation of Sobol indices or other UQ metrics would occur here
        once full QoIs are extracted in `data_processor.py`.

        For now, we'll just display the SALib problem definition.
        """
    )

    if run_simulations_action.value is not None: # Only define if we have run data
        salib_problem = define_salib_problem(PARAMETER_RANGES)
        mo.md("#### SALib Problem Definition:")
        mo.ui.code(str(salib_problem), language="python")

        # Placeholder for actual sensitivity analysis execution
        # For Sobol analysis with LHS, you might need a different `SALib.sample` or
        # utilize other UQ tools like `UQ_PhysiCell`.
        # if 'some_qoi_column' in run_simulations_action.value.columns:
        #     Y_values = run_simulations_action.value['some_qoi_column'].to_numpy()
        #     # Ensure parameter values are in the correct order as defined in PARAMETER_RANGES
        #     # This would come from the initial LHS DataFrame (generate_lhs_action.value)
        #     param_values_for_salib = generate_lhs_action.value[list(PARAMETER_RANGES.keys())].to_numpy()
        #     sobol_indices = run_sobol_analysis(salib_problem, param_values_for_salib, Y_values)
        #     if sobol_indices:
        #         mo.md("#### Sobol Indices:")
        #         mo.ui.code(str(sobol_indices), language="python")
        # else:
        #     mo.md("No specific QoI column found for sensitivity analysis yet. Expand `data_processor.py`.")
    else:
        mo.md("Run simulations first to define the SALib problem.")

    mo.md(
        f"""
        ---

        ## Next Steps

        1.  **Expand `data_processor.py`**: Implement the logic to extract meaningful Quantities of Interest (QoIs)
            from PhysiCell's MultiCellDS XML outputs using libraries like `physicell_tools` (if available for your PhysiCell version)
            and `MuSpAn` for spatial statistics.
        2.  **Integrate `UQ_PhysiCell`**: Use the `UQ_PhysiCell` package for robust uncertainty quantification and
            sensitivity analysis, especially for LHS-generated samples.
        3.  **Visualize Results**: Create interactive plots and dashboards in Marimo to visualize QoIs, parameter distributions,
            and sensitivity analysis results (e.g., bar plots of Sobol indices, scatter plots of parameters vs. QoIs).
        4.  **Refine PhysiCell Model**: Continue to develop your PhysiCell model (e.g., adding dendritic cells, NK cells)
            and their rules based on your biological hypotheses.
        """
    )
    return


if __name__ == "__main__":
    app.run()
