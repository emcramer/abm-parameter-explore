# python_scripts/sensitivity_analysis.py

from SALib.analyze import sobol
from SALib.util import read_param_file
import pandas as pd
import numpy as np

def define_salib_problem(parameter_ranges: dict) -> dict:
    """
    Defines the SALib problem dictionary based on the parameter ranges used for LHS.

    Args:
        parameter_ranges (dict): Dictionary of parameter names and their [min, max] ranges.

    Returns:
        dict: A SALib-compatible problem dictionary.
    """
    names = list(parameter_ranges.keys())
    bounds = np.array([parameter_ranges[p] for p in names])
    
    problem = {
        'num_vars': len(names),
        'names': names,
        'bounds': bounds
    }
    return problem

def run_sobol_analysis(problem: dict, param_values: np.ndarray, y_values: np.ndarray):
    """
    Runs Sobol sensitivity analysis.
    
    Args:
        problem (dict): SALib problem definition.
        param_values (np.ndarray): The N-D array of parameter samples (from LHS).
        y_values (np.ndarray): The 1-D array of QoI values corresponding to each parameter sample.
        
    Returns:
        dict: Dictionary containing Sobol indices (S1, S2, ST).
    """
    # Ensure y_values is 1-D
    if y_values.ndim > 1:
        if y_values.shape[1] == 1:
            y_values = y_values.flatten()
        else:
            raise ValueError("y_values must be a 1-D array for Sobol analysis or have only one column.")

    # Sobol analysis does not use param_values directly as input; it uses the samples generated
    # by SALib's own `sample` function. However, for a post-hoc analysis on LHS data,
    # you would typically use an extension of Sobol for LHS or other UQ methods.
    # For a direct SALib Sobol analysis, we would need a different sampling strategy.
    # For now, this is a placeholder. If using LHS, you might use other methods
    # like Random Forest-based sensitivity analysis or `UQ_PhysiCell`'s specific methods.

    # Placeholder: If you generated samples using SALib.sample.sobol, then you would use:
    # Si = sobol.analyze(problem, Y, calc_second_order=True, print_to_console=True)
    
    print("\nSobol sensitivity analysis (placeholder):")
    print("To perform full Sobol analysis, the sampling strategy needs to be compatible with SALib's `sample.sobol` function.")
    print("For LHS samples, consider methods like Morris or custom analyses using `UQ_PhysiCell`.")
    
    # For now, we'll just return an empty dict for Sobol indices
    return {}

if __name__ == "__main__":
    # Example Usage:
    param_ranges = {
        'oxygen_uptake_rate_tumor': [5.0, 15.0],
        'tumor_cycle_entry_half_max_oxygen': [15.0, 30.0],
    }
    problem = define_salib_problem(param_ranges)
    print("SALib Problem Definition:\n", problem)

    # Dummy QoI data for a hypothetical successful run
    # In a real scenario, this would come from your data_processor.py output
    dummy_param_values = np.array([
        [7.5, 20.0],
        [12.0, 25.0],
        [6.0, 18.0]
    ])
    dummy_y_values = np.array([100.5, 150.2, 80.1])
    
    # run_sobol_analysis(problem, dummy_param_values, dummy_y_values) # This call would require SALib's own sampling
    
    print("\nSensitivity analysis script is a utility, primarily defined here.")