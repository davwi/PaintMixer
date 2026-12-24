"""
AI Tool Usage Disclaimer: In part, AI-based tools were used to assist during the implementation of this codebase for occasional debugging and questions related to basic syntax and usage of native and third-party functions. AI was used to create boilerplate docstrings from the type hints. All code has been reviewed, and tested line-by-line by the author. The author considers this usage as minor, similar to using search engines and package documentation.

This module contains functions relating to color formulation.

Examples:
    >>> from paintmixer.unmix import calc_results_unmix
    >>> reference_name = "Name_Painting_mountain"
    >>> target_hex_list = ["#8594b1","#909db7","#93a4b3","#a2a4b8","#a4b1b4","#b1afb9","#b3bcb9","#c3bdc2","#bbc7b8"]
    >>> pixel_count_list = [2000000] * len(target_hex_list)
    >>> df_results, results_txt = calc_results_unmix(target_hex_list=target_hex_list, #required
                                                    KS_dict=KS_dict, #required
                                                    pixel_count_list=pixel_count_list, 
                                                    illuminant="D50",
                                                    reference_name=reference_name,  
                                                    material="Acrylic",
                                                    total_pixels=4724*3543, 
                                                    canvas_size_cm2=30*40,
                                                    DE00_tolerance=0.05,
                                                    calc_method="minset_MI_var", #minset_MI_var
                                                    scale_error_in_gram=0.00075, # eval process variablility
                                                    var_weight = 1,
                                                    cii_weight = 0,	
                                                    mi_weight = 0,
                                                    K_inst = 1, # SPIN = 1, SPEX = 0
                                                    )
    >>> print(results_txt)

References:
    - G. Sapunov, Deep learning with JAX. Shelter Island: Manning, 2024.
"""

from paintmixer.utils import *
import os # for data import/export
import numpy as np # for everything
from typing import Any, List, Tuple, Dict, Union # for type hints
import pandas as pd
import time
from scipy.optimize import differential_evolution # for unmix version
import itertools
from scipy.optimize import minimize
import random
from contextlib import redirect_stdout # optional to not show CLI output 


import jax # pip install --upgrade "jax[cpu]"
import jax.numpy as jnp
import logging

logging.basicConfig(format='%(message)s', level=logging.WARNING)
logger = logging.getLogger(__name__) # Using __name__ is best practice for modules

jax.config.update("jax_enable_x64", True) # because we do scientific computing on a cpu, we change from the 32 bit default used for GPU computation https://docs.jax.dev/en/latest/default_dtypes.html

# global variables in all caps (PEP8)
# maybe, make functions internal with leading underscore and add docstring mostly to API functions? improves readability. In vscodium hover over the function definition name, and rename all occurences with F2. good refactoring help.

try:
    import pygmo as pg
    #from skopt import gp_minimize
    #from skopt.space import Categorical, Integer, Real
    #from skopt.utils import use_named_args
    import optuna
    HAS_ALL_PACKAGES = True
except ImportError:
    HAS_ALL_PACKAGES = False
    ImportError_txt = "Missing dependencies. Please install them via: pip install \".[optimize]\""

TRUE_LEDGER = {"total_calls": 0} # global tracker for objective function calls

# Table 6.17: D65, 1931, 10nm; Table 6.9: D50, 1931, 10nm
ASTM_E308_WEIGHTS = {
    'D65': jnp.array([
        [0.097, 0.311, 1.164, 2.400, 3.506, 3.755, 3.298, 2.141, 1.001, 0.293, 0.028, 0.054, 0.581, 1.668, 2.860, 4.257, 5.632, 6.960, 8.344, 8.676, 9.120, 8.568, 7.119, 5.049, 3.522, 2.112, 1.229, 0.658, 0.331, 0.142, 0.074], # Wx
        [0.003, 0.009, 0.033, 0.092, 0.221, 0.413, 0.662, 0.973, 1.509, 2.107, 3.288, 5.122, 7.082, 8.833, 9.472, 9.830, 9.446, 8.709, 7.901, 6.357, 5.379, 4.259, 3.149, 2.070, 1.370, 0.794, 0.454, 0.240, 0.120, 0.051, 0.027], # Wy
        [0.460, 1.477, 5.581, 11.684, 17.532, 19.729, 18.921, 14.161, 8.730, 4.623, 2.769, 1.584, 0.736, 0.421, 0.191, 0.081, 0.034, 0.018, 0.015, 0.009, 0.007, 0.003, 0.001, 0.000, 0.000, 0.000, 0.000, 0.000, 0.000, 0.000, 0.000]  # Wz
    ], dtype=jnp.float64), 
    'D50': jnp.array([
        [0.058, 0.191, 0.751, 1.592, 2.519, 2.824, 2.556, 1.717, 0.832, 0.250, 0.025, 0.047, 0.538, 1.590, 2.770, 4.210, 5.662, 7.092, 8.681, 9.175, 9.966, 9.556, 8.099, 5.835, 4.199, 2.539, 1.517, 0.831, 0.423, 0.178, 0.096], # Wx
        [0.002, 0.005, 0.021, 0.060, 0.158, 0.310, 0.511, 0.776, 1.246, 1.783, 2.892, 4.610, 6.586, 8.435, 9.185, 9.733, 9.503, 8.882, 8.225, 6.728, 5.884, 4.752, 3.584, 2.392, 1.633, 0.954, 0.560, 0.304, 0.153, 0.064, 0.035], # Wy
        [0.277, 0.906, 3.603, 7.747, 12.593, 14.834, 14.659, 11.344, 7.240, 3.934, 2.447, 1.432, 0.688, 0.403, 0.186, 0.080, 0.035, 0.019, 0.016, 0.010, 0.008, 0.003, 0.002, 0.000, 0.000, 0.000, 0.000, 0.000, 0.000, 0.000, 0.000]  # Wz
    ], dtype=jnp.float64)
}

EPSILON = 1e-12 # machine eps prevent div by zero

def _KS_to_SD_jax(K, S, K1, K2, K_inst):
    """Implements the conversion between K and S characterization and spectral distribution for JAX tracing.
	
    References:
		- R. S. Burns, Billmeyer and Saltzmann’s Principles of Color Technology, 4th. Wiley, 2019, isbn: 978-1-119-36722-2
    """
    k_s = K / jnp.clip(S, min=EPSILON)
    R_inf = 1.0 + k_s - jnp.sqrt(k_s**2 + 2.0 * k_s + EPSILON)
    R_total = K_inst * K1 + (((1.0 - K1) * (1.0 - K2) * R_inf)/ (jnp.clip(1.0 - (K2 * R_inf), min=EPSILON)))#saunderson correction
    return R_total

def _SD_to_XYZ_jax(R, astm_weights):
    """Implements conversion between spectral distribution and CIE XYZ using the ASTM E308 weights for JAX tracing.
	References:
		- https://cie.co.at/data-tables
		- ASTM International, “Standard Practice for Computing the Colors of Objects by Using the CIE System,” 2018. doi: 10.1520/E0308-18.
    """
    X = jnp.sum(R * astm_weights[0]) # channel value is sum of the 31 discrete values
    Y = jnp.sum(R * astm_weights[1])
    Z = jnp.sum(R * astm_weights[2])
    return jnp.stack([X, Y, Z]) # range 0-100 not 0-1 as in interative

def _XYZ_to_Lab_jax(XYZ, white_point):
    """Implements conversion between CIE XYZ color space and CIELab (L*a*b* version) for JAX tracing.

	References:
		- B. J. Lindbloom, “A Continuity Study of the CIE L* Function.” [Online]. Available: http://www.brucelindbloom.com/index.html?Eqn_XYZ_to_Lab.html
		- B. J. Lindbloom, “Chromatic Adaptation.” [Online]. Available: http://www.brucelindbloom.com/index.html?Eqn_ChromAdapt.html
        - B. J. Lindbloom, “XYZ to Lab.” [Online]. Available: http://www.brucelindbloom.com/index.html?Eqn_XYZ_to_Lab.html
    """
    xyz_norm = XYZ / white_point # XYZ range 0-100
    f_xyz = jnp.where(xyz_norm > (216/24389), jnp.power(xyz_norm, 1/3), ((((24389/27) * xyz_norm) + (16.0)) / 116.0)) # 0.008856 -> 216/24389 and 903.3 -> 24389/27 after http://www.brucelindbloom.com/Eqn_XYZ_to_Lab.html; the iternative fct uses the cie standard
    L = 116.0 * f_xyz[1] - 16.0
    a = 500.0 * (f_xyz[0] - f_xyz[1])
    b = 200.0 * (f_xyz[1] - f_xyz[2])
    return jnp.stack([L, a, b])

def _delta_e_2000_jax(lab1, lab2):
    """ This is a version of the DE00 metric using only jnp functions for JAX tracing, provided by the jax.numpy wrapper. This code is adapted from the vectorized version also used in the image processing GIMP function (also adds epsilon here).

	References:
		- G. Sharma, W. Wu, and E. N. Dalal, “The CIEDE2000 color-difference formula: Implementation notes, supplementary test data, and mathematical observations,” Color Research &amp; Application, vol. 30, no. 1, pp. 21–30, 2004, doi: 10.1002/col.20070.
    """
    KL, KC, KH = 1.0, 1.0, 1.0
    L1, a1, b1 = lab1
    L2, a2, b2 = lab2

    # 1. Calculate Ci_p, hi_p
    C1 = jnp.sqrt(a1**2 + b1**2 + EPSILON)
    C2 = jnp.sqrt(a2**2 + b2**2 + EPSILON)
    mean_C = (C1 + C2) / 2 
    G = 0.5 * (1 - jnp.sqrt(mean_C**7 / (mean_C**7 + 25**7 + EPSILON)))   
    a1_p = (1 + G) * a1
    a2_p = (1 + G) * a2  
    C1_p = jnp.sqrt(a1_p**2 + b1**2 + EPSILON)
    C2_p = jnp.sqrt(a2_p**2 + b2**2 + EPSILON)
    h1_p = jnp.degrees(jnp.arctan2(b1, a1_p)) % 360 
    h2_p = jnp.degrees(jnp.arctan2(b2, a2_p)) % 360 

    # 2. Calc dL_p, dC_p , dH_p 
    dL_p = L2 - L1
    dC_p = C2_p - C1_p
    h_diff = h2_p - h1_p
    h_sum = h1_p + h2_p
    c_prod_zero = (C1_p * C2_p == 0)
    dh_p_conditions = [
      c_prod_zero,
      (jnp.abs(h_diff) <= 180) & (~c_prod_zero), 
      (h_diff > 180) & (~c_prod_zero),
      (h_diff < -180) & (~c_prod_zero)
    ]
    dh_p_choices = [
      0.0, 
      h_diff, 
      h_diff - 360.0, 
      h_diff + 360.0
    ]  
    dh_p = jnp.select(dh_p_conditions, dh_p_choices)
    dH_p = 2 * jnp.sqrt(C1_p * C2_p) * jnp.sin(jnp.radians(dh_p / 2))

    # 3. Calculate DE2000
    mean_L_p = (L1 + L2) / 2
    mean_C_p = (C1_p + C2_p) / 2
    mean_h_conditions = [
      c_prod_zero,
      (jnp.abs(h_diff) <= 180) & (~c_prod_zero),
      (jnp.abs(h_diff) > 180) & (h_sum < 360) & (~c_prod_zero),
      (jnp.abs(h_diff) > 180) & (h_sum >= 360) & (~c_prod_zero)
    ]
    mean_h_choices = [
      h_sum, 
      h_sum / 2, 
      (h_sum + 360) / 2, 
      (h_sum - 360) / 2
    ]
    mean_h_p = jnp.select(mean_h_conditions, mean_h_choices)
    
    T = (1 - 0.17 * jnp.cos(jnp.radians(mean_h_p - 30)) +
             0.24 * jnp.cos(jnp.radians(2 * mean_h_p)) +
             0.32 * jnp.cos(jnp.radians(3 * mean_h_p + 6)) -
             0.20 * jnp.cos(jnp.radians(4 * mean_h_p - 63))) 
    
    d_theta = 30 * jnp.exp(-((mean_h_p - 275) / 25)**2)
    S_L = 1 + (0.015 * (mean_L_p - 50)**2) / jnp.sqrt(20 + (mean_L_p - 50)**2)
    S_C = 1 + 0.045 * mean_C_p
    S_H = 1 + 0.015 * mean_C_p * T
    R_C = 2 * jnp.sqrt(mean_C_p**7 / (mean_C_p**7 + 25**7 + EPSILON))
    R_T = -R_C * jnp.sin(jnp.radians(2 * d_theta))
    result = jnp.sqrt((dL_p / (KL * S_L))**2 + 
                     (dC_p / (KC * S_C))**2 + 
                     (dH_p / (KH * S_H))**2 + 
                     R_T * (dC_p / (KC * S_C)) * (dH_p / (KH * S_H)) + EPSILON)
    return result

def _jax_objective_slsqp(c, K_mat, S_mat, K1_mat, K2_mat, Lab_target, weights, white_point, K_inst):
    """This function is the objective function for SciPy's SLSQP method."""
    c_shaped = jnp.expand_dims(c, 1)

    K_combined  = jnp.sum(c_shaped * K_mat, axis=0)
    S_combined  = jnp.sum(c_shaped * S_mat, axis=0)
    K1_combined = jnp.sum(c_shaped * K1_mat, axis=0)
    K2_combined = jnp.sum(c_shaped * K2_mat, axis=0)
    
    R_mix = _KS_to_SD_jax(K_combined, S_combined, K1_combined, K2_combined, K_inst)
    XYZ_blend = _SD_to_XYZ_jax(R_mix, weights)
    Lab_mixture = _XYZ_to_Lab_jax(XYZ_blend, white_point)
    
    return _delta_e_2000_jax(Lab_mixture, Lab_target)

compiled_value_and_grad_slsqp = jax.jit(jax.value_and_grad(_jax_objective_slsqp, argnums=0)) #needs to be before the unmix function

def _jax_objective_bfgs(c_raw, K_mat, S_mat, K1_mat, K2_mat, Lab_target, weights, white_point, K_inst):
    """This function is the objective function for SciPy's L-BFGS-B method, using softmax to get the sum-to-1 constraint."""
    c = jax.nn.softmax(c_raw)
    c_shaped = jnp.expand_dims(c, 1)

    K_combined  = jnp.sum(c_shaped * K_mat, axis=0)
    S_combined  = jnp.sum(c_shaped * S_mat, axis=0)
    K1_combined = jnp.sum(c_shaped * K1_mat, axis=0)
    K2_combined = jnp.sum(c_shaped * K2_mat, axis=0)
    
    R_mix = _KS_to_SD_jax(K_combined, S_combined, K1_combined, K2_combined, K_inst)
    XYZ_blend = _SD_to_XYZ_jax(R_mix, weights)
    Lab_mixture = _XYZ_to_Lab_jax(XYZ_blend, white_point)

    return _delta_e_2000_jax(Lab_mixture, Lab_target)

compiled_value_and_grad_bfgs = jax.jit(jax.value_and_grad(_jax_objective_bfgs, argnums=0)) #needs to be before the unmix function

def _unmix_jax_gradient_bfgs(XYZ_target: List[float], KS_dict_in: Dict[str, Dict[str, np.ndarray]], illuminant: str = 'D65', K_inst: float = None, DE00_limit: float = None, conc: List[float] = None) -> Tuple[float, Dict[str, float], np.ndarray, int]:
    """This function uses JAX to calculate the Jacobian for SciPy's L-BFGS-B method via automatic differentiation. We use softmax to get the sum-to-1 constraint."""
    XYZ_target = np.maximum(XYZ_target, 1e-6) # this optimizer can not handle the input hex value '#000000', so the target needs to be a little over 0, otherwise it fails for some reason.
    XYZ_target_j = jnp.array(XYZ_target * 100.0, dtype=jnp.float64)

    pigment_names = list(KS_dict_in.keys())
    num_pigments = len(pigment_names)
    K_mat = jnp.array([d['K_value'] for d in KS_dict_in.values()], dtype=jnp.float64)
    S_mat = jnp.array([d['S_value'] for d in KS_dict_in.values()], dtype=jnp.float64)
    K1_mat = jnp.expand_dims(jnp.array([d['K1'] for d in KS_dict_in.values()], dtype=jnp.float64), 1)
    K2_mat = jnp.expand_dims(jnp.array([d['K2'] for d in KS_dict_in.values()], dtype=jnp.float64), 1)
    weights = ASTM_E308_WEIGHTS[illuminant]
    white_point = jnp.sum(weights, axis=1)
    k_inst_val = jnp.array(K_inst, dtype=jnp.float64)
    Lab_target_j = _XYZ_to_Lab_jax(XYZ_target_j, white_point)
    
    # scipy optimize with JAX provided gradients
    def scipy_callback_bridge(c_np):
        # transform JAX arrays to standard NumPy for Scipy
        loss_j, grad_j = compiled_value_and_grad_bfgs(c_np, K_mat, S_mat, K1_mat, K2_mat, Lab_target_j, weights, white_point, k_inst_val)
        return float(loss_j), np.array(grad_j, dtype=np.float64)

    if conc is not None:
        c0 = conc
    else:
        c0 = np.ones(num_pigments, dtype=np.float64) / num_pigments
    
    bounds = [(0.0, 1.0) for _ in range(num_pigments)]

    res = minimize(
        fun=scipy_callback_bridge,
        x0=c0,
        method='L-BFGS-B', # SLSQP also works (with actual constraints)
        jac=True,
        #bounds=bounds, # because we are in softmax space, we dont want bounds, we handle that with softmax
        options={
                    'ftol': 1e-6,  # stop if loss doesn't improve
                    'maxiter': 25   # cap it
                }
        )

    # some conversion for this calc_method
    res_x = jax.nn.softmax(res.x) # if we take the softmax of the logits, then it results in weights that match the target (see objective function) 
    out_dict = dict(zip(pigment_names, res_x))

    # calc final_XYZ
    c_shaped = jnp.expand_dims(jnp.array(res_x), 1)
    K_combined  = jnp.sum(c_shaped * K_mat, axis=0)
    S_combined  = jnp.sum(c_shaped * S_mat, axis=0)
    K1_combined = jnp.sum(c_shaped * K1_mat, axis=0)
    K2_combined = jnp.sum(c_shaped * K2_mat, axis=0)
    R_mix = _KS_to_SD_jax(K_combined, S_combined, K1_combined, K2_combined, k_inst_val)
    final_XYZ = np.array(_SD_to_XYZ_jax(R_mix, weights))/ 100.0 # convert back to 0-1 range

    return res_x, res.fun, res.nfev, out_dict, final_XYZ

def _unmix_jax_gradient_slsqp(XYZ_target: List[float], KS_dict_in: Dict[str, Dict[str, np.ndarray]], illuminant: str = 'D65', K_inst: float = None, DE00_limit: float = None, conc: List[float] = None) -> Tuple[float, Dict[str, float], np.ndarray, int]:
    """This function uses JAX to calculate the Jacobian for SciPy's SLSQP method via automatic differentiation."""
    XYZ_target = np.maximum(XYZ_target, 1e-6) # this optimizer can not handle the input hex value '#000000', so the target needs to be a little over 0, otherwise it fails for some reason. this is already handled by the first optimizer in this case, but just for good measure lets do it twice
    XYZ_target_j = jnp.array(XYZ_target * 100.0, dtype=jnp.float64)

    pigment_names = list(KS_dict_in.keys())
    num_pigments = len(pigment_names)
    K_mat = jnp.array([d['K_value'] for d in KS_dict_in.values()], dtype=jnp.float64)
    S_mat = jnp.array([d['S_value'] for d in KS_dict_in.values()], dtype=jnp.float64)
    K1_mat = jnp.expand_dims(jnp.array([d['K1'] for d in KS_dict_in.values()], dtype=jnp.float64), 1)
    K2_mat = jnp.expand_dims(jnp.array([d['K2'] for d in KS_dict_in.values()], dtype=jnp.float64), 1)
    weights = ASTM_E308_WEIGHTS[illuminant]
    white_point = jnp.sum(weights, axis=1)
    k_inst_val = jnp.array(K_inst, dtype=jnp.float64)
    Lab_target_j = _XYZ_to_Lab_jax(XYZ_target_j, white_point)
    
    # scipy optimize with JAX provided gradients
    def scipy_callback_bridge(c_np):
        # transform JAX arrays to standard NumPy for Scipy
        loss_j, grad_j = compiled_value_and_grad_slsqp(c_np, K_mat, S_mat, K1_mat, K2_mat, Lab_target_j, weights, white_point, k_inst_val)
        return float(loss_j), np.array(grad_j, dtype=np.float64)

    if conc is not None:
        c0 = conc
    else:
        c0 = np.ones(num_pigments, dtype=np.float64) / num_pigments

    bounds = [(0.0, 1.0) for _ in range(num_pigments)]
    constraints = {
        'type': 'eq',
        'fun': lambda c: np.sum(c) - 1.0,
        #'jac': lambda c: np.ones(num_pigments, dtype=np.float64)
    }

    res = minimize(
        fun=scipy_callback_bridge,
        x0=c0,
        method='SLSQP',# if lbfgsb use normalized in the objective
        jac=True,
        bounds=bounds,
        constraints=constraints,
        options={'ftol': 1e-6, 
                    'maxiter': 200
                    }
    )

    out_dict = dict(zip(pigment_names, res.x))

    # calc final_XYZ
    c_shaped = jnp.expand_dims(jnp.array(res.x), 1)
    K_combined  = jnp.sum(c_shaped * K_mat, axis=0)
    S_combined  = jnp.sum(c_shaped * S_mat, axis=0)
    K1_combined = jnp.sum(c_shaped * K1_mat, axis=0)
    K2_combined = jnp.sum(c_shaped * K2_mat, axis=0)
    R_mix = _KS_to_SD_jax(K_combined, S_combined, K1_combined, K2_combined, k_inst_val)
    final_XYZ = np.array(_SD_to_XYZ_jax(R_mix, weights))/ 100.0 # convert back to 0-1 range

    return res.x, res.fun, res.nfev, out_dict, final_XYZ

def _softmax_objective(x, mask, K_mat, S_mat, K1_mat, K2_mat, Lab_target, weights, white_point, K_inst):
    """This is the objective function for the JAX calculation method's gradient descent algorithm. We use softmax to get a sum-to-1 constraint working."""
    c = jax.nn.softmax(jnp.where(mask == 1.0, x, -1e50))# we use softmax to enforce the sum to 1 constraint the active pigments are passed, the others are given the value e^{-1e50} which is basically 0. the reason to use softmax is because it is differentiable but has the sumto1 property, so we just add it to the list of functions that jax has to go through and get the constraint for free. Now this means that we dont perform the optimization in the domain of changing ratios of pigments, we change the logits aka x as log, that when send through softmax, result in ratios, that result in .... a color difference of 0. 
    c_shaped = jnp.expand_dims(c, 1)# le broadcasting to Nx1 for K_mat NxM elementwise 
    K_combined  = jnp.sum(c_shaped * K_mat, axis=0)
    S_combined  = jnp.sum(c_shaped * S_mat, axis=0)
    K1_combined = jnp.sum(c_shaped * K1_mat, axis=0)
    K2_combined = jnp.sum(c_shaped * K2_mat, axis=0)
    R_mix = _KS_to_SD_jax(K_combined, S_combined, K1_combined, K2_combined, K_inst)
    Lab_mixture = _XYZ_to_Lab_jax(_SD_to_XYZ_jax(R_mix, weights), white_point)
    return _delta_e_2000_jax(Lab_mixture, Lab_target)

def _single_combination_optimizer_jaxopt(mask_penalty, K_mat, S_mat, K1_mat, K2_mat, Lab_target, weights, white_point, K_inst, steps, lr): 
    """This function shows how to implement a JAX compatible BFGS algorithm in our JAX calculation method using the jaxopt package. Experimental, not used currently anywhere but only here for reference!"""
    # this version uses jaxopt bfgs to find the solution at once. its slower? Yes. Could also try jaxopt.LBFGS but should be similar.
    import jaxopt 
    x_init = jnp.zeros_like(mask_penalty)
    # jaxopt BFGS alternative
    solver = jaxopt.BFGS(
        fun=_softmax_objective,
        maxiter=steps,
    )
    final_x, state = solver.run(
        x_init, mask_penalty, K_mat, S_mat, K1_mat, K2_mat, 
        Lab_target, weights, white_point, K_inst
    )
    final_concentrations = jax.nn.softmax(jnp.where(mask_penalty == 1.0, final_x, -1e50))
    #logger.debug(state._fields)# ('iter_num', 'value', 'grad', 'stepsize', 'error', 'H', 'aux', 'num_fun_eval', 'num_grad_eval', 'num_linesearch_iter')
    return final_concentrations, state.error  # only final loss is what i need

def _single_combination_optimizer(mask_penalty, K_mat, S_mat, K1_mat, K2_mat, Lab_target, weights, white_point, K_inst, steps, lr):
    """This function performs gradient descent for a single combination of pigments."""
    def scan_step_polyak(x_current, _):# do i need still the second argument?
        """This function implements a version of the Polyak step size SPS_safe to calculate the adaptable learning rate of the gradient descent algorithm.
        
        References:
            - D. Oikonomou and N. Loizou, “Safeguarded Stochastic Polyak Step Sizes for Non-smooth Optimization: Robust Performance Without Small (Sub)Gradients.” arXiv, 2025. doi: 10.48550/ARXIV.2512.02342.
        """
        loss, grad = jax.value_and_grad(_softmax_objective, argnums=0)(x_current, mask_penalty, K_mat, S_mat, K1_mat, K2_mat, Lab_target, weights, white_point, K_inst)
        # so this polyak step size variant simply adds an eps and make our learning rate adaptable. this works great for this problem
        grad_norm_sq = jnp.sum(grad ** 2) # squared norm of the gradient
        M = 1e-4 # safeguard prevents the denominator from getting too close to 0
        # SPSsafe: Keep numerator intact, safeguard the denominator
        sps_safe_lr = loss / jnp.maximum(grad_norm_sq, M) # the l_i^* is the lower bound of the loss which is 0 for de00 so we can just remove that
        x_next = x_current - sps_safe_lr * grad
        return x_next, loss

    x_init = jnp.zeros_like(mask_penalty)# initialize array with zeros
    final_x, loss_history = jax.lax.scan(scan_step_polyak, x_init, jnp.arange(steps))# we do scan_step on the initial array for steps; basically a for loop equivalent lax primitive
    final_concentrations = jax.nn.softmax(jnp.where(mask_penalty == 1.0, final_x, -1e50))# the returned final_x are softmaxed domains, so we need to perform softmax to convert them to appropriate concentrations, just as we did in the softmax objective funciton.
    return final_concentrations, loss_history[-1] # only final loss is what i need


# jax.jit() converts the jax.vmap into XLA. The vectorized map jax.vmap() takes the optimizer and the arguments. The first argument is the binary map that contains valid combinations between up to 4 colorants, the others are to be given to each of those active combinations. the last two are static, meaning they are not jax type but standard, which is step and learning rate.
vmapped_optimizer = jax.jit(jax.vmap(_single_combination_optimizer, in_axes=(0, None, None, None, None, None, None, None, None, None, None)), static_argnums=(9, 10))

def _unmix_filtered_jax(XYZ_target: List[int], KS_dict_in: Dict[str, Dict[str, np.ndarray]], DE00_limit: float, illuminant: str = None, mixture_weight_in_gram: float = None, scale_error_in_gram: float = None,var_weight: float = None,cii_weight: float = None, mi_weight: float = None, K_inst: float = None) -> Tuple[float, Dict[str, float]]:
    """This function uses JAX to perform the color formulation optimization."""
    def build_entry(conc, loss):        
        # we need to return the information in the format of the suitable_combinations_dict as used in other calc_methods, so this is required so we can reuse those functions
        #active_pigments = [i for i, c in enumerate(conc) if c > 1e-6]
        active_pigments  = np.where(masks_np[idx] > 0)[0]
        
        names = [pigment_names[i] for i in active_pigments]
        recipe = {names[j]: float(conc[active_pigments[j]]) for j in range(len(active_pigments))} # aka out_dict

        # calc final_XYZ
        K_blend = sum(c * KS_dict_in[name]['K_value'] for name, c in zip(names, [conc[active_pigments[j]] for j in range(len(active_pigments))]))
        S_blend = sum(c * KS_dict_in[name]['S_value'] for name, c in zip(names, [conc[active_pigments[j]] for j in range(len(active_pigments))]))
        K1_blend = sum(c * KS_dict_in[name]['K1'] for name, c in zip(names, [conc[active_pigments[j]] for j in range(len(active_pigments))]))
        K2_blend = sum(c * KS_dict_in[name]['K2'] for name, c in zip(names, [conc[active_pigments[j]] for j in range(len(active_pigments))]))
        xyz = SD_to_XYZ(KS_to_SD(K_blend, S_blend, K1_blend, K2_blend, K_inst), illuminant)
        #return str(names), [loss, recipe, xyz, {n: KS_dict_in[n] for n in names}] # last item is the comb_dict
        return str(names), {
            'loss': float(loss),
            'recipe': recipe,
            'xyz': xyz.tolist() if hasattr(xyz, 'tolist') else list(xyz),
            'comb_dict': {n: KS_dict_in[n] for n in names},
        }

    def expand_with_mask(conc_values, mask): # convert combinations_list back to full array; its shortened because that is fewer parameters to consider
        full_array = np.zeros_like(mask, dtype=np.float64)
        active_positions = np.where(mask > 0)[0]
        for i, pos in enumerate(active_positions):
            full_array[pos] = conc_values[i]
        
        return full_array

    # list all valid combinations of colorants and create a mask from that
    pigment_names = list(KS_dict_in.keys())
    pigment_values = list(KS_dict_in.values())
    num_total_pigments = len(pigment_names)
    all_combos = []
    combinations_list = []
    for k in range(1, 4 + 1):
        all_combos.extend(list(itertools.combinations(range(num_total_pigments), k)))
    
    masks_np = np.zeros((len(all_combos), num_total_pigments), dtype=np.float64)
    for idx, combo in enumerate(all_combos):
        masks_np[idx, combo] = 1.0
        comb_dict = {pigment_names[i]: pigment_values[i] for i in combo}
        combinations_list.append(comb_dict)
        
    masks_jnp = jnp.array(masks_np)

    # parameters and optimization run
    K_mat = jnp.array([d['K_value'] for d in KS_dict_in.values()], dtype=jnp.float64)
    S_mat = jnp.array([d['S_value'] for d in KS_dict_in.values()], dtype=jnp.float64)
    K1_mat = jnp.expand_dims(jnp.array([d['K1'] for d in KS_dict_in.values()], dtype=jnp.float64), 1)
    K2_mat = jnp.expand_dims(jnp.array([d['K2'] for d in KS_dict_in.values()], dtype=jnp.float64), 1) 
    weights = ASTM_E308_WEIGHTS[illuminant]
    white_point = jnp.sum(weights, axis=1)
    k_inst_val = jnp.array(K_inst, dtype=jnp.float64)
    XYZ_target = np.maximum(XYZ_target, 1e-6) # this optimizer can not handle the input hex value '#000000', so the target needs to be a little over 0, otherwise it fails for some reason.
    XYZ_target_jnp = jnp.array(XYZ_target * 100, dtype=jnp.float64) # conversion nightmare, i need 0-100 for jax; should really change that
    Lab_target_jnp = _XYZ_to_Lab_jax(XYZ_target_jnp, white_point)

    steps = 80 # is enough to find all the reasonable candidates for second optimization
    lr = 0.01 # actually not used when we use polyak method

    logger.debug(f"Processing {len(all_combos)} recipe combinations concurrently...")    
    start_time_vmapped_optimizer = time.perf_counter()
    raw_concentrations, final_losses = vmapped_optimizer(masks_jnp, K_mat, S_mat, K1_mat, K2_mat, Lab_target_jnp, weights, white_point, k_inst_val, steps, lr)
    final_losses.block_until_ready()#if we use the timer we need this to measure correctly
    end_time_vmapped_optimizer = time.perf_counter()
    logger.debug(f"All calculations completed in {end_time_vmapped_optimizer - start_time_vmapped_optimizer:.4f} seconds!")

    # second optimization step on the good combinations and we convert to familiar format for additional metrics etc.
    # identify good combinations for second optimization and append to suitable combinations dictionary
    raw_concentrations = np.asarray(raw_concentrations) # as array does not create a copy like array so its better
    final_losses = np.asarray(final_losses)
    suitable = {}
    sec_nfev_sum = 0
    for idx, combo in enumerate(all_combos):
        loss = float(final_losses[idx])
        conc = raw_concentrations[idx]
        mask_positions = np.where(masks_np[idx] > 0)[0]
        active_pigments = [float(conc[p]) for p in mask_positions]
        if loss <= np.maximum(DE00_limit, 1): # we should look at good mixtures more closely
            sec_conc, sec_loss, sec_nfev,_,_ = _unmix_jax_gradient_bfgs(XYZ_target, combinations_list[idx], illuminant, K_inst, DE00_limit, active_pigments)
            sec_nfev_sum += sec_nfev
            if sec_loss <= DE00_limit: 
                full_conc = expand_with_mask(sec_conc, masks_np[idx])
                suitable.update([build_entry(full_conc, sec_loss)])


    # fallback, if we get less than x solutions, we reconsider the top x*5 solutions, maybe they have a hard time to match the target
    min_num_combinations = 5#np.maximum(int(len(all_combos)/10), 15)#len(all_combos)#5 # len(all_combos)
    if len(suitable) < min_num_combinations:
        logger.debug(f"Only {len(suitable)} suitable solutions found, filling up to 5 with best remaining candidates...")
        #sorted_indices = sorted(range(len(all_combos)), key=lambda i: float(final_losses[i]))
        sorted_indices = np.argsort(final_losses)

        needed = np.clip(min_num_combinations * 5, None, len(all_combos)) #min_num_combinations - len(suitable) #len(all_combos)#
        added = 0
        for idx in sorted_indices:
            if added >= needed:
                break
            if idx in suitable:  # already in suitable dict
                continue
            
            # provide the initial values for the second optimization
            conc = raw_concentrations[idx]
            mask_positions = np.where(masks_np[idx] > 0)[0]
            active_pigments = [float(conc[p]) for p in mask_positions]
            sec_conc, sec_loss, sec_nfev,_,_ = _unmix_jax_gradient_bfgs(XYZ_target, combinations_list[idx], illuminant, K_inst, DE00_limit, active_pigments)
            sec_nfev_sum += sec_nfev
            added += 1
            full_conc = expand_with_mask(sec_conc, masks_np[idx])
            suitable.update([build_entry(full_conc, sec_loss)])

        # we keep only the best entry
        #best_k = min(suitable, key=lambda k: suitable[k]['loss'])
        #suitable = {best_k: suitable[best_k]}         
        suitable = dict(
            sorted(
                suitable.items(), 
                key=lambda item: item[1]['loss']
            )[:min_num_combinations]
        )

    # additional metrics like PV
    unmix_error, unmix_dict, final_XYZ, minset_MI_var_dict = _additional_metrics(suitable_combinations_dict=suitable,
                            XYZ_target=XYZ_target, 
                            DE00_limit=DE00_limit, 
                            illuminant=illuminant, 
                            mixture_weight_in_gram=mixture_weight_in_gram, 
                            scale_error_in_gram=scale_error_in_gram,
                            var_weight = var_weight,
                            cii_weight = cii_weight,	
                            mi_weight = mi_weight,
                            K_inst = K_inst,
                            use_process_variability_jax = True)

    nfev_sum = int(len(all_combos) * steps) + sec_nfev_sum # first vmap optimization and then second also

    return unmix_error, unmix_dict, final_XYZ, minset_MI_var_dict, nfev_sum, len(suitable)

def _pv_compute_de00_one_combo(noisy_unity_combo, K, S, K1, K2, Lab_target, weights, white_point, k_inst):
    """This function creates a jax.vmap() of all MC trials for a single combination of suitable colorant ratios."""
    def pv_compute_de00_single_mc(noisy_conc):
        K_blend = jnp.sum(noisy_conc[:, None] * K, axis=0)
        S_blend = jnp.sum(noisy_conc[:, None] * S, axis=0)
        K1_blend = jnp.sum(noisy_conc[:, None] * K1, axis=0)
        K2_blend = jnp.sum(noisy_conc[:, None] * K2, axis=0)
        
        R = _KS_to_SD_jax(K_blend, S_blend, K1_blend, K2_blend, k_inst)
        XYZ = _SD_to_XYZ_jax(R, weights)
        Lab = _XYZ_to_Lab_jax(XYZ, white_point)
        return _delta_e_2000_jax(Lab, Lab_target)
    
    return jax.vmap(pv_compute_de00_single_mc)(noisy_unity_combo) # for a combo we run 200 mc and for each we calc de00

# Lab_target, weights, white_point, k_inst are the same for all combinations so they are passed aka broadcast as None and not mapped
vmapped_pv = jax.jit(jax.vmap(_pv_compute_de00_one_combo, in_axes=(0, 0, 0, 0, 0, None, None, None, None)))

def _process_variability_jax(suitable_combinations_dict: Dict, mixture_weight_in_gram: float, scale_error_in_gram: float, illuminant: str, XYZ_target: List[float], K_inst: float, n_mc: int = 200) -> Dict:
    """Calculate the process variability for the list of potential solutions using JAX.

    Returns:
        Dict: Same dictionary with [mean_DE00, std_DE00] appended to each entry.

    References:
        - R. S. Burns, Billmeyer and Saltzmann's Principles of Color Technology,
          4th ed. Wiley, 2019. ISBN 978-1-119-36722-2.
    """
    MAX_PIGMENTS = 4  
    logger.debug("-------Calculate Process Variability (JAX)-------")
    keys = list(suitable_combinations_dict.keys())
    n_combos = len(keys)

    # Find number of spectral values
    first_comb_dict = next(iter(suitable_combinations_dict.values()))['comb_dict']
    spec_len = len(next(iter(first_comb_dict.values()))["K_value"])

    # generate JAX arrays
    init_dims = (n_combos, MAX_PIGMENTS, spec_len)
    cols = {
        "conc": np.zeros((n_combos, MAX_PIGMENTS)), 
        "K_value": np.zeros(init_dims), 
        "S_value": np.zeros(init_dims), 
        "K1": np.zeros(init_dims), 
        "K2": np.zeros(init_dims), 
        "mask": np.zeros((n_combos, MAX_PIGMENTS))
    }

    for i, k in enumerate(keys):
        v = suitable_combinations_dict[k]
        for j, (name, c) in enumerate(v['recipe'].items()): # from each recipe, we take each pigment and its concentration and mark it as contained in the mask column. then we add the characterization data for them to the jnp arrays as well
            entry = v['comb_dict'][name]
            cols["conc"][i, j] = c
            cols["mask"][i, j] = 1.0
            for col in ("K_value", "S_value", "K1", "K2"):
                cols[col][i, j] = entry[col]

    conc_jnp, K_jnp, S_jnp, K1_jnp, K2_jnp, mask_jnp = (jnp.array(cols[k]) for k in ("conc", "K_value", "S_value", "K1", "K2", "mask"))

    # input vars
    weights_jnp = jnp.array(ASTM_E308_WEIGHTS[illuminant])
    white_point = jnp.sum(weights_jnp, axis=1)
    Lab_target_jnp = _XYZ_to_Lab_jax(jnp.array(XYZ_target * 100, dtype=jnp.float64), white_point)
    k_inst_jnp = jnp.array(K_inst, dtype=jnp.float64)
    color_weights = conc_jnp * mixture_weight_in_gram  # (n_combos, max_pigments)

    #""" # numpy random number gen version
    # generate and add noise to the input; i use numpy and not jax because i want to keep the random seed
    noise = np.zeros((n_combos, n_mc, MAX_PIGMENTS), dtype=np.float64)
    np.random.seed(42)
    for i, k in enumerate(keys):
        n_active = len(suitable_combinations_dict[k]['recipe'])#how many colors
        noise[i, :, :n_active] = np.random.normal(loc=0.0, scale=scale_error_in_gram, size=(n_mc, n_active)) # (n_combos, n_mc, max_pigments)

    noisy_weights = jnp.clip((color_weights[:, None, :] + jnp.array(noise)) * mask_jnp[:, None, :], 0.0, None) # for active pigments, add weight and noise # bounded to positive because negative does not exist physically   # (n_combos, n_mc, max_pigments)

    sums = jnp.sum(noisy_weights, axis=-1, keepdims=True)  # (n_combos, n_mc, 1)
    noisy_unity = noisy_weights / jnp.clip(sums, min=EPSILON)  # (n_combos, n_mc, max_pigments)
    
    logger.debug(f"Processing {n_combos} combinations for {n_mc} MC iterations with JAX vmap.")

    # run vmap
    de00_all = vmapped_pv(noisy_unity, K_jnp, S_jnp, K1_jnp, K2_jnp, Lab_target_jnp, weights_jnp, white_point, k_inst_jnp)  # (n_combos, n_mc)
    #de00_all.block_until_ready() # no need if we convert to np after anyways
    de00_np = np.asarray(de00_all) # asarray does not create a copy like np.array, so its faster
    """
    # jax native random number gen version;
    # generate and add noise to the input with JAX but the seed is different from the numpy random seed
    master_key = jax.random.PRNGKey(42)
    keys_arr = jax.random.split(master_key, n_combos * n_mc).reshape(n_combos, n_mc, 2)
    noise = jax.vmap(jax.vmap(lambda k: jax.random.normal(k, (MAX_PIGMENTS,), dtype=jnp.float64)))(keys_arr) * scale_error_in_gram

    n_active_per_combo = jnp.array([len(suitable_combinations_dict[k]['recipe']) for k in keys])
    active_mask = jnp.arange(MAX_PIGMENTS)[None, None, :] < n_active_per_combo[:, None, None]
    noise = noise * active_mask.astype(jnp.float64)

    noisy_weights = jnp.clip((color_weights[:, None, :] + noise) * mask_jnp[:, None, :], 0.0, None)
    sums = jnp.sum(noisy_weights, axis=-1, keepdims=True)
    noisy_unity = noisy_weights / jnp.clip(sums, min=EPSILON)

    logger.debug(f"Processing {n_combos} combinations for {n_mc} MC iterations with JAX vmap.")

    de00_all = vmapped_pv(noisy_unity, K_jnp, S_jnp, K1_jnp, K2_jnp, Lab_target_jnp, weights_jnp, white_point, k_inst_jnp)
    de00_all.block_until_ready()
    de00_np = np.array(de00_all)
    """ 

    # uncomment below to compute residuals to check if we have no shift in the mean and if it matches the input uncertainty
    #orig_sums = jnp.sum(conc_jnp, axis=-1, keepdims=True)  # (n_combos, 1)
    #original_unity = conc_jnp / jnp.clip(orig_sums, min=EPSILON)  # (n_combos, max_pigments)
    #residuals = np.array(noisy_unity - original_unity[:, None, :])  # (n_combos, n_mc, max_pigments)

    for i, k in enumerate(keys):
        mean_de00 = float(np.mean(de00_np[i])) - suitable_combinations_dict[k]['loss'] # the pv is what is added on top of the input loss by the process, not incl. the loss
        std_de00 = float(np.std(de00_np[i]))# /np.sqrt(n_mc) if we want the std. error of the mean for a target
        #mean_res = float(np.mean(residuals[i]))
        #std_res = float(np.std(residuals[i]))
        suitable_combinations_dict[k]['process_variability'] = [mean_de00, std_de00]
        logger.debug(f"Check combination: {k}\n\tDE00: {mean_de00:.6f} pm {std_de00:.6f}")

    logger.debug("-------------------------------------------------")
    return suitable_combinations_dict

class _UDP_class:
    """User defined problem class used by pygmo to define the problem/objective function.
    """
    def __init__(self, XYZ_target, KS_dict, illuminant, K_inst, blocklist):
        """User defined problem class used by pygmo to define the problem/objective function.

        Args:
            XYZ_target (_type_): Input target to match.
            KS_dict (_type_): Colorant characterization database.
            illuminant (_type_): Scene illuminant
            K_inst (_type_): Measurement geometry
            blocklist (_type_): List of already found solutions that are now blocked from discovery
        """
        self.XYZ_target = XYZ_target
        self.KS_dict = KS_dict
        self.illuminant = illuminant
        self.K_inst = K_inst
        self.blocklist = blocklist#used by sade

        self.num_integers = 4
        self.max_index = len(KS_dict) - 1

    def unmix_objective(self, x, XYZ_target, KS_dict_in, illuminant, K_inst):
        normalized_x = x / np.sum(x+ 1e-12) #RuntimeWarning: invalid value encountered in divide
        Lab_1 = XYZ_to_Lab(mix_XYZ(normalized_x, KS_dict_in, illuminant, K_inst), illuminant)
        Lab_2 = XYZ_to_Lab(XYZ_target, illuminant)
        DE00 = delta_e_2000(Lab_1, Lab_2)
        global TRUE_LEDGER
        TRUE_LEDGER["total_calls"] += 1
        return DE00

    def fitness(self, x):
        """The fitness function checks if the index combination has been blocked, for the blocklist approach, and then calculates the DE00 difference using the objective function.

        Args:
            x: The current solution

        Returns:
            List[float]: The loss as the DE00 distance to the target value
        """
        floats = x[0:4]
        indexes = np.round(x[4:8]).astype(int)# internally these are floats, so round ; pygmo want them at then end of array
        full_vector = np.zeros(len(self.KS_dict))

        unique_ints, inverse_indices = np.unique(indexes, return_inverse=True)# inverse indices gives indexes unique int positions i.e. [11, 32, 11, 20] -> [11, 20, 32], [0, 2, 0, 1]
        combined_floats = np.bincount(inverse_indices, weights=floats) # sum the float according to inverse indicies

        # for sade blocklist approach; if we already have the combination, discourage the optimizer from looking here
        sort_order = np.argsort(indexes)
        sorted_integers = indexes[sort_order]
        int_key = tuple(sorted_integers)
        if int_key in self.blocklist:
            return [float('inf')]

        for idx, val in zip(unique_ints, combined_floats):
            full_vector[idx] = val

        loss = self.unmix_objective(full_vector, self.XYZ_target, self.KS_dict, self.illuminant, self.K_inst)
        return [loss]

    def get_bounds(self):
        """The ratios can be a fraction between 0 and 1, and the index is an integer.
        """
        float_lb = [0.0, 0.0, 0.0, 0.0]
        float_ub = [1.0, 1.0, 1.0, 1.0]
        int_lb = [0.0, 0.0, 0.0, 0.0]
        int_ub = [float(self.max_index)] * self.num_integers
        return (float_lb + int_lb, float_ub + int_ub)

    def get_nix(self):
        return self.num_integers # tell pygmo how many integers are returned

def _main_PSO(KS_dict: Dict, XYZ_target: list[float], illuminant: str, K_inst: int, loss_threshold: float, num_islands: int, pop_size: int, **kwargs) -> Dict:
    """Use the particle swarm optimization algorithm (PSO) from pygmo package, to find the best combination of colorants and their ratios that match the target value. We use the pygmo archipelago to spawn num_islands number of parallel calculations. After the run, we combine the solutions from all runs into a single dedublicated list.

    Args:
        KS_dict (Dict): _description_
        XYZ_target (list[float]): _description_
        illuminant (str): _description_
        K_inst (int): _description_
        loss_threshold (float): _description_
        num_islands (int): _description_
        pop_size (int): _description_
        **kwargs: Additional keyword arguments.
            optimized_params (Dict): Contains the meta-optimized control parameters for the algorithm.

    Returns:
        Dict: Dictionary of valid solutions, meaning combinations and ratios that result in an acceptable loss 
    """
    MY_SEED = 42
    blocklist = {}
    prob_block = pg.problem(_UDP_class(XYZ_target=XYZ_target, KS_dict=KS_dict, illuminant=illuminant, K_inst=K_inst, blocklist=blocklist))
    logger.debug("Running parallel optimizations across isolated islands...")

    # if we run the optimization, we use params to pass the current values to the algo
    pso_params = kwargs.get('optimized_params', None)
    if pso_params is not None:   
        cleaned_params = {
            "gen": int(pso_params["gen"]),
            "omega": float(pso_params["omega"]),
            "eta1": float(pso_params["eta1"]),
            "eta2": float(pso_params["eta2"]),
            "max_vel": float(pso_params["max_vel"]),
            "variant": int(pso_params["variant"]),
            "neighb_type": int(pso_params["neighb_type"]),
            "neighb_param": int(pso_params["neighb_param"]),
            "memory": bool(pso_params["memory"]),
        }
        algo = pg.algorithm(pg.pso(**cleaned_params, seed=MY_SEED))
    else:
        # combination of meta-optimized and hand-tuned
        pso_instance_res = pg.pso(
            gen=int(123),
            omega=float(0.6712893255009111),
            eta1=float(0.3232095446366246),
            eta2=float(1.8389518373438294),
            max_vel=float(0.27818336454368214),
            variant=int(1),
            neighb_type=int(2),
            neighb_param=int(5),
            memory=bool(True),
            seed=MY_SEED)
        algo = pg.algorithm(pso_instance_res)#pg.pso(seed=MY_SEED+round_idx,**pso_instance))

    topo = pg.topology(pg.unconnected()) # isolated islands to prevent convergence
    archi = pg.archipelago(n=num_islands, algo=algo, prob=prob_block, pop_size=pop_size, t=topo, seed=MY_SEED)
    archi.evolve()
    archi.wait_check() 
    
    # extract solutions from each island and combine to single output
    all_solutions = {}
    total_cumulative_nfe = 0
    for isl in archi:
        pop = isl.get_population()
        x_vals = pop.get_x()
        f_vals = pop.get_f()
        total_cumulative_nfe += pop.problem.get_fevals()
        for x, f in zip(x_vals, f_vals):
            loss = f[0]
            
            floats_UDP = x[0:4]
            integers_UDP = np.round(x[4:8]).astype(int)
            # dedublicate
            integers, inverse_indices = np.unique(integers_UDP, return_inverse=True)
            floats = np.bincount(inverse_indices, weights=floats_UDP)
            
            floats_normalized = floats / np.sum(floats)
            
            sort_order = np.argsort(integers)
            sorted_integers = integers[sort_order]
            sorted_floats = floats_normalized[sort_order]
            int_key = tuple(sorted_integers)
            ordered_array = np.concatenate([sorted_integers, sorted_floats])
            
            if int_key not in all_solutions:
                all_solutions[int_key] = {"array": ordered_array, "loss": loss}
            elif loss < all_solutions[int_key]["loss"]:
                all_solutions[int_key] = {"array": ordered_array, "loss": loss}

    valid_solutions = {k: v for k, v in all_solutions.items() if v["loss"] <= loss_threshold}# keep solutions under the threshold
    if not valid_solutions:
        logger.debug(f"\nFound no solutions under the threshold value. Keeping the smallest finding.")
        smallest_key = min(all_solutions, key=lambda k: all_solutions[k]["loss"])
        valid_solutions = {smallest_key: all_solutions[smallest_key]}

    suitable_combinations_dict = _write_optimization_results(valid_solutions, KS_dict, illuminant, K_inst)

    return suitable_combinations_dict, total_cumulative_nfe

def _main_DE(KS_dict: Dict, XYZ_target: list[float], illuminant: str, K_inst: int, loss_threshold: float, num_islands: int, pop_size: int, **kwargs) -> Dict:
    """Use the self-adaptive differential evolution algorithm (SADE) from pygmo package, to find the best combination of colorants and their ratios that match the target value. Instead of using a single pass, as with PSO, we run multiple rounds of the algorithm and block the found solutions inbetween, so the algorithm has to find new solutions. We use the pygmo archipelago to spawn num_islands number of parallel calculations. After the run, we combine the solutions from all runs into a single dedublicated list.

    Args:
        KS_dict (Dict): _description_
        XYZ_target (list[float]): _description_
        illuminant (str): _description_
        K_inst (int): _description_
        loss_threshold (float): _description_
        num_islands (int): _description_
        pop_size (int): _description_
        **kwargs: Additional keyword arguments.
            optimized_params (Dict): Contains the meta-optimized control parameters for the algorithm.

    Returns:
        Dict: Dictionary of valid solutions, meaning combinations and ratios that result in an acceptable loss.
    """
    MY_SEED = 42
    all_solutions = {}
    total_cumulative_nfe = 0

    # if we run the optimization, we use params to pass the current values to the algo
    optimized_params = kwargs.get('optimized_params', None)
    if optimized_params is not None:
        sade_settings = {
            "gen": int(optimized_params["gen"]),
            "variant": int(optimized_params["variant"]),
            "variant_adptv": int(optimized_params["variant_adptv"]),
            "ftol": float(optimized_params["ftol"]),
            "xtol": float(optimized_params["xtol"]),
            "memory": bool(optimized_params["memory"]),
        } 
    else:
        # combination of meta-optimized and hand-tuned
        sade_settings = {
            "gen": int(100),
            "variant": int(6),
            "memory": bool(True),
            "variant_adptv": int(1),
        }

    shared_blocked_dict = {}
    prob_block = pg.problem(_UDP_class(XYZ_target=XYZ_target, KS_dict=KS_dict, illuminant=illuminant, K_inst=K_inst, blocklist=shared_blocked_dict))
    logger.debug("Running parallel optimizations across isolated islands...")
    discovery_rounds = 2 # adjust here
    for round_idx in range(discovery_rounds):
        logger.debug(f"\nRound {round_idx + 1}...")
        algo = pg.algorithm(pg.sade(seed=MY_SEED+round_idx,**sade_settings))
        topo = pg.topology(pg.unconnected())
        archi = pg.archipelago(n=num_islands, algo=algo, prob=prob_block, pop_size=pop_size, t=topo,seed=MY_SEED+round_idx)
        archi.evolve()
        archi.wait_check() 

        logger.debug(f"Round {round_idx + 1} complete. Extracting unique solutions...")

        # extract solutions from each island and combine to single output
        for isl in archi:
            pop = isl.get_population()
            x_vals = pop.get_x()
            f_vals = pop.get_f()
            total_cumulative_nfe += pop.problem.get_fevals()
            for x, f in zip(x_vals, f_vals):
                loss = f[0]
                floats_UDP = x[0:4]
                integers_UDP = np.round(x[4:8]).astype(int)
                # dedublicate
                integers, inverse_indices = np.unique(integers_UDP, return_inverse=True)
                floats = np.bincount(inverse_indices, weights=floats_UDP)
                floats_normalized = floats / np.sum(floats)
                
                sort_order = np.argsort(integers)
                sorted_integers = integers[sort_order]
                sorted_floats = floats_normalized[sort_order]
                int_key = tuple(sorted_integers)
                ordered_array = np.concatenate([sorted_integers, sorted_floats])

                # Update the shared memory manager so the NEXT round blocks this combination
                if int_key not in shared_blocked_dict:
                    shared_blocked_dict[int_key] = True     

                if int_key not in all_solutions:
                    all_solutions[int_key] = {"array": ordered_array, "loss": loss}
                elif loss < all_solutions[int_key]["loss"]:
                    all_solutions[int_key] = {"array": ordered_array, "loss": loss}

        logger.debug(f"Found {len(shared_blocked_dict)} unique attempts in round {round_idx + 1}.")  

    valid_solutions = {k: v for k, v in all_solutions.items() if v["loss"] <= loss_threshold}# keep solutions under the threshold
    if not valid_solutions:
        logger.debug(f"\nFound no solutions under the threshold value. Keeping the smallest finding.")
        smallest_key = min(all_solutions, key=lambda k: all_solutions[k]["loss"])
        valid_solutions = {smallest_key: all_solutions[smallest_key]}

    suitable_combinations_dict = _write_optimization_results(valid_solutions, KS_dict, illuminant, K_inst)

    return suitable_combinations_dict, total_cumulative_nfe

def _write_optimization_results(valid_solutions: dict, KS_dict: dict, illuminant: str, K_inst: int) -> Dict:
    """Format and print the return values from the metaheuristic optimization methods for additional metric evaluation.

    Args:
        valid_solutions (dict): A dict of the solutions found by the algorithm
        KS_dict (dict): The colorant characterization dataset
        illuminant (str): Scene illuminant
        K_inst (int): Measurement geometry

    Returns:
        Dict: Dictionary of solutions for further evaluation
    """
    logger.debug(f"\nGlobal optimization finished.")
    logger.debug(f"Found {len(valid_solutions)} unique solutions.")
    valid_solutions = [{"array": data["array"], "loss": data["loss"]} for data in valid_solutions.values()] #convert to list
    keys_list = list(KS_dict.keys())
    suitable_combinations_dict = {}
    for idx, item in enumerate(valid_solutions):
        arr = item["array"]
        fun = item["loss"]
        
        midpoint = len(arr) // 2 # // floor division gives int back
        integer_indices = arr[0:midpoint].astype(int)
        ratios = arr[midpoint:len(arr)]
        corresponding_keys = [keys_list[i] for i in integer_indices]
        full_vector = np.zeros(len(KS_dict))
        for idx, val in zip(integer_indices, ratios):
            full_vector[idx] = val
        
        logger.debug("Valid Solution:")
        logger.debug(f"  Final Loss Value    : {fun:.6f}")
        logger.debug(f"  Indices (first 4)   : {integer_indices}")
        logger.debug(f"  Dictionary Keys     : {corresponding_keys}")
        logger.debug(f"  Ratios  (last 4)    : {np.round(ratios, 4)} | Sum: {np.sum(ratios):.2f}")
        logger.debug(f"  Full 8-Element Array: {np.round(arr, 4)}")

        final_XYZ = mix_XYZ(full_vector, KS_dict, illuminant, K_inst)
        comb_dict = {k: KS_dict[k] for k in corresponding_keys if k in KS_dict}
        out_dict = dict(zip(list(comb_dict.keys()), ratios))
        suitable_combinations_dict[str(comb_dict.keys())] = {'loss': fun, 'recipe': out_dict, 'xyz': final_XYZ, 'comb_dict': comb_dict, }
    
    return suitable_combinations_dict

def _additional_metrics(suitable_combinations_dict: Dict, XYZ_target: List[float], DE00_limit: float, illuminant: str, mixture_weight_in_gram: float, scale_error_in_gram: float, var_weight: float,cii_weight: float, mi_weight: float, K_inst: float, **kwargs) -> Dict:
    """Calculate additional metrics for all valid solutions, to find the best option.

    Args:
        suitable_combinations_dict (Dict): Dictionary of found solutions.
        XYZ_target (List[int]): The target color to match
        DE00_limit (float): Allowed CIEDE2000 color difference.
        illuminant (str): Scene illuminant
        mixture_weight_in_gram (float): The weight of the mixture.
        scale_error_in_gram (float): Process error for scale.
        var_weight (float): Weighting factor for process variability.
        cii_weight (float): Weighting factor for color inconstancy index.
        mi_weight (float): Weighting factor for metameric index.
        K_inst (float): Define if you want model SPIN = 1, SPEX = 0, or inbetween
        **kwargs: Additional keyword arguments.
            use_process_variability_jax (bool, optional): If true, we use the JAX vectorized version for calculation

    Returns:
        dict: Dictionary of all valid solutions and their performance in additional metrics.
    """
    logger.debug("-------------------------------------------------")# end set finding

    # Calculate Metameric Index
    envs = {"D65": [0.5], "D50": [0.5]} # dict of all the envs to check for mi
    suitable_combinations_dict = _metameric_index(suitable_combinations_dict, illuminant, envs, XYZ_target, K_inst)

    # Calculate Process Variability
    use_process_variability_jax = kwargs.get('use_process_variability_jax', False)# if true run filter step for bfgs method once on all targets
    #scale_error_in_gram = 0.005
    #mixture_weight_in_gram = 1 # externally calc for area
    if use_process_variability_jax == True:
        suitable_combinations_dict = _process_variability_jax(suitable_combinations_dict=suitable_combinations_dict, mixture_weight_in_gram=mixture_weight_in_gram, scale_error_in_gram=scale_error_in_gram, illuminant=illuminant, XYZ_target=XYZ_target, K_inst=K_inst)   
    else:
        suitable_combinations_dict = _process_variability(suitable_combinations_dict=suitable_combinations_dict, mixture_weight_in_gram=mixture_weight_in_gram, scale_error_in_gram=scale_error_in_gram, illuminant=illuminant, XYZ_target=XYZ_target, K_inst=K_inst)

    # calculate cii
    suitable_combinations_dict = _CII_DE00(suitable_combinations_dict, illuminant, envs)

    logger.debug("---------------------Results---------------------")
    for key, value in suitable_combinations_dict.items():
        mi_value = value['metameric_index']
        pv_mean = value['process_variability'][0]  # [mean, std]
        cii_value = value['cii']
        
        value['simple_score'] = mi_value + pv_mean
        
        # weighted composite score
        total_weight = var_weight + mi_weight + cii_weight
        if total_weight > 0:
            weighted_score = ((mi_weight * mi_value) + (var_weight * pv_mean) + (cii_weight * cii_value)) / total_weight
        else:
            weighted_score = 0.0
        
        value['weighted_score'] = weighted_score
    
        logger.debug(f"Combination {key}:")
        logger.debug(f"\t Ratios:                         {value['recipe']}")
        logger.debug(f"\t Metameric Index (DE00):         {value['metameric_index']:.4f}")
        logger.debug(f"\t Process Variability (DE00):     {value['process_variability'][0]:.4f}")
        logger.debug(f"\t CII_delta_H_00:                 {value['cii']:.4f}")
        logger.debug(f"\t Simple Score (MI + PV):         {value['simple_score']:.4f}")
        logger.debug(f"\t Weighted Score (MI+PV+CII):     {value['weighted_score']:.4f}")

    best_key, best_value = min(suitable_combinations_dict.items(),key=lambda kv: kv[1]['weighted_score']) #kv[1]is value
    
    logger.debug("\nBest combination:")
    logger.debug(f"\t Combination ID: {best_key}")
    logger.debug(f"\t {mi_weight}x Metameric Index (DE00):      {best_value['metameric_index']:.4f}")
    logger.debug(f"\t {var_weight}x Process Variability (DE00): {best_value['process_variability'][0]:.4f}")
    logger.debug(f"\t {cii_weight}x CII_delta_H_00:             {best_value['cii']:.4f}")
    logger.debug(f"\t Weighted Score:                           {best_value['weighted_score']:.4f}")

    logger.debug("-------------------------------------------------")

    unmix_error, unmix_dict, final_XYZ = best_value['loss'], best_value['recipe'], best_value['xyz']
    minset_MI_var_dict = {k: best_value[k] for k in best_value if k not in {'loss', 'recipe', 'xyz'}}
    return [unmix_error, unmix_dict, final_XYZ, minset_MI_var_dict] #best value is itself a dict

def calc_results_unmix(
    target_hex_list: List[str], KS_dict: Dict[str, Dict[str, np.ndarray]], reference_name: str = "calc_results_unmix", 
    pixel_count_list: List[int] = None, illuminant: str = None, material: str = None, 
    total_pixels: int = None, canvas_size_cm2: float = None, DE00_tolerance: float = 1.0, calc_method: str = "JAX", scale_error_in_gram: float = None, var_weight: float = 1.0, cii_weight: float = 0.0, mi_weight: float = 0.0, K_inst: float = 1, **kwargs
) -> Tuple[pd.DataFrame, str]:
    """
    Calculates results based on unmixing of colors and pixel counts.

    Args:
        target_hex_list (List[str]): List of target hex color values. Could also be in XYZ with range [0,1]
        KS_dict (Dict[str, Dict[str, np.ndarray]]): Dictionary containing K and S values for each colorant.
        reference_name (str): Name for the reference image (default: "calc_results_unmix").
        pixel_count_list (List[int], optional): List of pixel counts for each target color.
        illuminant (str): Scene illuminant
        material (str, optional): Type of material ("Acrylic" or "Oil").
        total_pixels (int, optional): Total number of pixels in the canvas.
        canvas_size_cm2 (float, optional): Size of the canvas in cm^2.
        DE00_tolerance (float): Allowed CIEDE2000 color difference.
        calc_method (str): Calculation method to find a match.
        scale_error_in_gram (float): Process error for scale.
        var_weight (float): Weighting factor for process variability.
        cii_weight (float): Weighting factor for color inconstancy index.
        mi_weight (float): Weighting factor for metameric index.
        K_inst (float): Define if you want model SPIN = 1, SPEX = 0, or inbetween
        **kwargs: Additional keyword arguments.
            BFGS_filtered (bool, optional): If true, the target values are pre-filtered via convex hull containment of the available KS_dict pigments. This is done to reduce the number of colorant combinations to test with the more expensive optimization loop with the SciPy L-BFGS-B algorithm. Works with calculation method "L-BFGS-B".
            optimize_params (bool, optional): If true, we perform meta-optimization of the control parameters for the calc method. Works with calculation method "PSO" and "SADE".
            verbose (bool, optional): If true, we print the logging/debug information to the terminal, which add wall-clock time to the code execution.
            pop_size (int, optional): He can adjust the population size for certain calculation methods to scale with the input KS_dict size.
            algorithm_performance_metrics (bool, optional): If true, we return an addtional dictionary of various performance metrics; this is used for benchmarking.

    Returns:
        Tuple[pd.DataFrame, str]: DataFrame containing results and a string summary of the results.
    """
    
    result_rows = []
    results_string = ""
    counter = 1
    nfev_total = 0
    len_suitable_combinations_dict = 0
    time_hull_construction = 0

    from paintmixer.filter import filter_KS_dict # to prevent circular import, only import it here
    filtered_dict_bool = kwargs.get('BFGS_filtered', False)# if true run filter step for bfgs method once on all targets
    if filtered_dict_bool and ((calc_method == "minset_MI_var") or (calc_method == "L-BFGS-B")):
        time_filtered_dict = time.perf_counter()
        input_dict, time_hull_construction = filter_KS_dict(KS_dict=KS_dict, target_hex_list=target_hex_list, illuminant=illuminant, K_inst=K_inst, max_length=4)
        time_filtered_dict_end = time.perf_counter()
        wall_time_elapsed_filtered_dict = time_filtered_dict_end - time_filtered_dict
    else:
        if filtered_dict_bool: print(f"Option BFGS_filtered only works with calculation method \"L-BFGS-B\".\n")
        input_dict = KS_dict
        wall_time_elapsed_filtered_dict = 0

    optimize_params = kwargs.get('optimize_params', False)
    if optimize_params and (calc_method == "PSO" or calc_method == "SADE"):
        logger.debug(f"Running metaoptimization of {calc_method} parameters.")
        optimized_params, optimized_pop_size = _optimize_parameters(calc_method, KS_dict, "#8594b1", illuminant, K_inst, DE00_tolerance) # just example run
        logger.debug("\nMetaoptimization done.\n")
    else:
        optimized_params = None
        optimized_pop_size = None 

    verbose = kwargs.get('verbose', False)
    if verbose:
        logger.setLevel(logging.DEBUG)   # full
    else:
        logger.setLevel(logging.WARNING) # small

    start_time_full = time.perf_counter()
    for idx, element in enumerate(target_hex_list):
        print(f"-------calc_unmix_results:{str(element)}--{idx+1} of {len(target_hex_list)}-------") # results
        # CAT            
        if isinstance(element, str):
            hex_input = element
            element_XYZ = ChromAdapt_XYZ(sRGB_to_XYZ(HEX_to_sRGB(element)), "D65", illuminant)
        elif (np.max(target_hex_list) > 1):
            print(f"Notice: XYZ values were out of [0, 1] range (max detected: {np.max(target_hex_list):.2f}). Automatically normalized to [0, 1].")
            element_XYZ = ChromAdapt_XYZ((np.array(element) / 100.0), "D65", illuminant)
        else:
            element_XYZ = ChromAdapt_XYZ(element, "D65", illuminant)
        element_sRGB = XYZ_to_sRGB(element_XYZ, illuminant)
        logger.debug(f"CAT D65 to D50 applied: Change from {HEX_to_sRGB(hex_input)} to {str(np.round(element_sRGB,4))}")

        # weight calculations
        area_args_num = sum(arg is not None for arg in [canvas_size_cm2, total_pixels, pixel_count_list, material])
        if area_args_num == 4:
            paint_area = _pix2cm2(canvas_size_cm2=canvas_size_cm2, 
                        canvas_pix=total_pixels, 
                        pixels=pixel_count_list[idx] # number of pixels of the color
                        )
            
            area_adjusted_weight_factor = _area_to_weight(paint_area, material=material) # this is needed paint in dezigram
        elif area_args_num == 1 or area_args_num == 2 or area_args_num == 3:
            raise ValueError("You need to specify total_pixels, pixel_count_list, material and canvas_size_cm2 for area calculations.")
        else:
            paint_area = 0
            area_adjusted_weight_factor = 1

        # methods
        if (calc_method == "minset_MI_var") or (calc_method == "L-BFGS-B"):
            if any(arg is None for arg in [scale_error_in_gram, var_weight, cii_weight, mi_weight]): raise ValueError("Missing argument for calculation method.")
            v, nfev_sum, num_valid_solutions = _unmix_filtered(XYZ_target=element_XYZ, 
                                    KS_dict_in=input_dict, 
                                    DE00_limit=DE00_tolerance, 
                                    illuminant=illuminant, 
                                    mixture_weight_in_gram=(0.1*area_adjusted_weight_factor), 
                                    scale_error_in_gram=scale_error_in_gram,
                                    var_weight = var_weight,
                                    cii_weight = cii_weight,	
                                    mi_weight = mi_weight,
                                    K_inst = K_inst,
                                    gradient=False)

            unmix_error, unmix_dict, final_XYZ, minset_MI_var_dict = v[0], v[1], v[2], v[3]

            nfev_total += nfev_sum
            len_suitable_combinations_dict += num_valid_solutions
        elif calc_method == "L-BFGS-B+JAC":
            if any(arg is None for arg in [scale_error_in_gram, var_weight, cii_weight, mi_weight]): raise ValueError("Missing argument for calculation method.")
            v, nfev_sum, num_valid_solutions = _unmix_filtered(XYZ_target=element_XYZ, 
                                    KS_dict_in=input_dict, 
                                    DE00_limit=DE00_tolerance, 
                                    illuminant=illuminant, 
                                    mixture_weight_in_gram=(0.1*area_adjusted_weight_factor), 
                                    scale_error_in_gram=scale_error_in_gram,
                                    var_weight = var_weight,
                                    cii_weight = cii_weight,	
                                    mi_weight = mi_weight,
                                    K_inst = K_inst,
                                    gradient=True)

            unmix_error, unmix_dict, final_XYZ, minset_MI_var_dict = v[0], v[1], v[2], v[3]
            nfev_total += nfev_sum
            len_suitable_combinations_dict += num_valid_solutions
        elif calc_method == "JAX":
            if any(arg is None for arg in [scale_error_in_gram, var_weight, cii_weight, mi_weight]): raise ValueError("Missing argument for calculation method.")
            unmix_error, unmix_dict, final_XYZ, minset_MI_var_dict, nfev_sum, num_valid_solutions = _unmix_filtered_jax(XYZ_target=element_XYZ, 
                                    KS_dict_in=input_dict, 
                                    DE00_limit=DE00_tolerance, 
                                    illuminant=illuminant, 
                                    mixture_weight_in_gram=(0.1*area_adjusted_weight_factor), 
                                    scale_error_in_gram=scale_error_in_gram,
                                    var_weight = var_weight,
                                    cii_weight = cii_weight,	
                                    mi_weight = mi_weight,
                                    K_inst = K_inst)

            nfev_total += nfev_sum
            len_suitable_combinations_dict += num_valid_solutions
        elif calc_method == "PSO":
            if not HAS_ALL_PACKAGES: raise ImportError(ImportError_txt)
            if any(arg is None for arg in [scale_error_in_gram, var_weight, cii_weight, mi_weight]): raise ValueError("Missing argument for calculation method.")   
            pop_size = optimized_pop_size or kwargs.get('pop_size', 50)# checks from left to right, so stops if optimized exists, else take kwargs else take 50       
            suitable_combinations_dict, nfev_sum = _main_PSO(KS_dict=KS_dict, 
                                                            XYZ_target=element_XYZ, 
                                                            illuminant=illuminant, 
                                                            K_inst=K_inst, 
                                                            loss_threshold=DE00_tolerance, 
                                                            num_islands=16, 
                                                            pop_size=pop_size, 
                                                            optimized_params=optimized_params) #params={'gen': 50}

            v = _additional_metrics(suitable_combinations_dict=suitable_combinations_dict,
                                    XYZ_target=element_XYZ, 
                                    DE00_limit=DE00_tolerance, 
                                    illuminant=illuminant, 
                                    mixture_weight_in_gram=(0.1*area_adjusted_weight_factor), 
                                    scale_error_in_gram=scale_error_in_gram,
                                    var_weight = var_weight,
                                    cii_weight = cii_weight,	
                                    mi_weight = mi_weight,
                                    K_inst = K_inst)

            unmix_error, unmix_dict, final_XYZ, minset_MI_var_dict = v[0], v[1], v[2], v[3]
            nfev_total += nfev_sum
            len_suitable_combinations_dict += len(suitable_combinations_dict)
        elif calc_method == "SADE":
            if not HAS_ALL_PACKAGES: raise ImportError(ImportError_txt)
            if any(arg is None for arg in [scale_error_in_gram, var_weight, cii_weight, mi_weight]): raise ValueError("Missing argument for calculation method.")
            pop_size = optimized_pop_size or kwargs.get('pop_size', 100)
            suitable_combinations_dict, nfev_sum = _main_DE(KS_dict=KS_dict, 
                                                            XYZ_target=element_XYZ, 
                                                            illuminant=illuminant, 
                                                            K_inst=K_inst, 
                                                            loss_threshold=DE00_tolerance, 
                                                            num_islands=16, 
                                                            pop_size=pop_size,
                                                            optimized_params=optimized_params) #params={'gen': 50}

            v = _additional_metrics(suitable_combinations_dict=suitable_combinations_dict,
                                    XYZ_target=element_XYZ, 
                                    DE00_limit=DE00_tolerance, 
                                    illuminant=illuminant, 
                                    mixture_weight_in_gram=(0.1*area_adjusted_weight_factor), 
                                    scale_error_in_gram=scale_error_in_gram,
                                    var_weight = var_weight,
                                    cii_weight = cii_weight,	
                                    mi_weight = mi_weight,
                                    K_inst = K_inst)

            unmix_error, unmix_dict, final_XYZ, minset_MI_var_dict = v[0], v[1], v[2], v[3]
            nfev_total += nfev_sum
            len_suitable_combinations_dict += len(suitable_combinations_dict)
        else:
            raise ValueError("Unknown calculation method.")

        # generate output values
        result_all = {
            'reference_name': reference_name,
            'index': counter,
            'pixel_count': pixel_count_list[idx] if pixel_count_list is not None else "None",
            'material': material,
            'paint_area_cm2': paint_area,
            'area_adjusted_weight_factor': area_adjusted_weight_factor,
            'target_hex': target_hex_list[idx],
            'target_sRGB': HEX_to_sRGB(target_hex_list[idx]),
            'deltaE00': unmix_error,
            'final_XYZ': final_XYZ,
            'calculated_sRGB': XYZ_to_sRGB(final_XYZ, illuminant),
            'calculated_Lab': XYZ_to_Lab(final_XYZ, illuminant),
        }
        
        # Add dictionary values at the end
        #if (calc_method == "minset_MI_var") or (calc_method == "PSO"):
        result_all.update(minset_MI_var_dict)
        result_all.update(unmix_dict)	
        result_rows.append(result_all)

        # results_string
        sorted_colorants = sorted(unmix_dict.items(), key=lambda item: item[1], reverse=True)     
        cumulative_sum = 0
        sorted_colorants_addedup = [
            (key, (cumulative_sum := cumulative_sum + value))  # Cumulative sum update
            for key, value in sorted_colorants
        ]

        sorted_colorants_string = "\n\t".join(f"{key:<20}:\t {(value*area_adjusted_weight_factor):.4f}" for key, value in sorted_colorants_addedup)

        results_string += "\nreference_name: " + str(reference_name) + "_" + str(counter) + "\ntarget_sRGB: " + str(np.round(element_sRGB,0)) + "\nprimary DE00: " + str(np.round(unmix_error,4)) + "\ncalculated_sRGB: " + str(np.round(XYZ_to_sRGB(final_XYZ, illuminant), 0)) + "\nFormulation in dezigram to cover: " + str(round(paint_area)) + "cm^2\n\t" + str(sorted_colorants_string) + "\n\n"

        counter += 1

    logger.debug(f"Total sum of NFE: {nfev_total}")
    logger.debug(f"Manual tracking of objective function calls by optimizer: {TRUE_LEDGER["total_calls"]}")
    TRUE_LEDGER["total_calls"] = 0 # reset
    end_time_full = time.perf_counter()
    wall_time_elapsed = end_time_full - start_time_full
    logger.debug(f"Total wall time: {wall_time_elapsed:.6f} seconds")
    # generate output df, string
    df_results = pd.DataFrame(result_rows)

    # number of colorants used per recipe
    first_colorant_col = df_results.columns.get_loc('weighted_score') + 1

    cols_after = df_results.columns[first_colorant_col:]
    non_nan_count = df_results.loc[:, cols_after].notna().sum(axis=1)
    df_results['colorant_count'] = df_results.loc[:, cols_after].notna().sum(axis=1)

    # calculate process var. overall mean and std
    def combine_from_lists(means,stds,n):
        """ So we find the pooled metric from the groups with different means by dividing the total sum of squared deviation into a within group and between group part. This works because of the law of total variance. So Var=SS/dof -> SS=dof*Var
        
        References:
            - J. K. Blitzstein, Introduction to probability, Second edition. in Chapman & Hall/CRC texts in statistical science. Boca Raton: CRC Press, 2019.
            - https://standarddeviationcalculator.app/uk/learn/combined-mean-standard-deviation
            - https://www.itl.nist.gov/div898/handbook/prc/section4/prc431.htm
        """
        means, stds = np.asarray(means), np.asarray(stds)
        #means_baseline = np.array(df_results["deltaE00"].tolist())
        #means = means - means_baseline # we want to measure the pv added to mismatches, using the initial means from pv increases the between group variances because of bad outliers. Using the diff to the theoretical optimum better shows how the "processing" changes the accuracy. 
        mu = np.mean(means)
        
        ss_within = (n - 1) * np.sum(stds ** 2) # sum of the variances * dof for the groups equals sum of squared deviations
        ss_between = n * np.sum((means - mu) ** 2) # sum of distances to grand mean * group size
        ss_total = ss_within + ss_between

        pct_between_var = (ss_between / ss_total) * 100 # how much of the std. dev. is due to between group difference. Does a mismatch drag it down or the pv?
        
        N = n * len(means)
        return mu, np.sqrt((ss_total) / (N - 1)), pct_between_var #  sample std. dev. from the sum of squared deviations

    mu, std, pct_between_var = combine_from_lists(df_results["process_variability"].str[0].tolist(), df_results["process_variability"].str[1].tolist(), 200) # n=200 because pv runs 200 tries on the ratios each time

    # are we filtered or not?
    if isinstance(KS_dict, dict) and all(isinstance(val, list) for val in KS_dict.values()):
        initial_dict = {}
        for list_key, dict_list in KS_dict.items():
            for comb in dict_list:
                initial_dict.update(comb)
    else:
        initial_dict = KS_dict

    # append settings to resultsstring
    # i could also print the ksdict for reproducibility, buts its too long i think "\n\tKS_dict: "+ str(initial_dict)+
    results_string += "Settings:\n\ttarget_hex_list: " + str(target_hex_list) + "\n\tIlluminant: " + str(illuminant) + "\n\tMaterial: " + str(material) + "\n\tDE00_tolerance: "+ str(DE00_tolerance) + "\n\tcalc_method " + str(calc_method) + "\n\tvar_weight: "+ str(var_weight) + "\n\tcii_weight: " + str(cii_weight) + "\n\tmi_weight: "+ str(mi_weight) + "\n\tK_inst: "+ str(K_inst) +"\n\n\tSummary:\n\t\tMean DE00: "+ str(df_results["deltaE00"].mean()) +"\n\t\tapproximate process variability (DE00): "+ str(mu)+" pm "+ str(std) + "\n\n"

    algorithm_performance_metrics = kwargs.get('algorithm_performance_metrics', False)
    if algorithm_performance_metrics == True:
        return df_results, results_string, {"algorithm": str(calc_method), "KS_dict_len": len(KS_dict),"mean_of_mean_pv_mu": mu, "mean_of_mean_pv_std": std, "pct_between_var": pct_between_var,"mean_wall_time_elapsed":wall_time_elapsed/len(target_hex_list), "mean_nfev":nfev_total/len(target_hex_list), "mean_len_suitable_combinations_dict": len_suitable_combinations_dict/len(target_hex_list), "target_hex_list_len": len(target_hex_list), "mean_loss": np.mean(df_results["deltaE00"].tolist()), "mean_colorant_count": np.mean(df_results["colorant_count"].tolist()), "time_hull_construction": time_hull_construction, "wall_time_elapsed_filtered_dict": wall_time_elapsed_filtered_dict}

    return df_results, results_string

def _optimize_parameters(algo: str, KS_dict: Dict, XYZ_target: List[float], illuminant: str, K_inst: int, loss_threshold: float) -> Tuple[Dict, int]:
    """The function is a meta-optimizer that tunes PSO or SADE to find control parameters that result in max number of solution in min. wall-clock time. It uses optuna and its default tree-structured parzen estimator to traverse the solution landscape and min-max normalization to handle the multiobjective's combined score.

    Args:
        algo (str): The algorithm to optimize
        KS_dict (Dict): Dictionary containing K and S values for each colorant.
        XYZ_target (List[float]): The target color value
        illuminant (str): illuminant (str): Scene illuminant
        K_inst (int): Define if you want model SPIN = 1, SPEX = 0, or inbetween
        loss_threshold (float): Allowed CIEDE2000 color difference.

    Raises:
        ValueError: If the algorithm is not configured, we can not optimize it.

    Returns:
        Tuple[Dict, int]: Dictionary of optimized parameters, resulting in the most solutions found. And the opzimized pop_size separately.
        
    """
    def objective(trial):
        pop_size = trial.suggest_int("pop_size", 50, 200)
        params = {}
        if algo == "PSO":
            params['gen'] = trial.suggest_int('gen', 80, 150)
            params['omega'] = trial.suggest_float('omega', 0.1, 1.0)
            params['eta1'] = trial.suggest_float('eta1', 0.0, 4.0)
            params['eta2'] = trial.suggest_float('eta2', 0.0, 4.0)
            params['max_vel'] = trial.suggest_float('max_vel', 0.01, 1.0)
            params['variant'] = trial.suggest_int('variant', 1, 6)
            params['neighb_type'] = trial.suggest_int('neighb_type', 1, 4)
            params['neighb_param'] = trial.suggest_int('neighb_param', 1, 10)
            params['memory'] = trial.suggest_categorical('memory', [True, False])
        elif algo == "SADE":
            params['gen'] = trial.suggest_int('gen', 50, 100)
            params['variant'] = trial.suggest_int('variant', 1, 18)
            params['variant_adptv'] = trial.suggest_int('variant_adptv', 1, 2)
            params['ftol'] = trial.suggest_float('ftol', 1e-8, 1e-2, log=True)# log=True optimizes in logarithmic not linear scale
            params['xtol'] = trial.suggest_float('xtol', 1e-8, 1e-2, log=True)
            params['memory'] = trial.suggest_categorical('memory', [True, False])
        else:
            raise ValueError("Unknown algorithm for optimization.")

        start_time = time.perf_counter()
        XYZ_target = sRGB_to_XYZ(HEX_to_sRGB("#8594b1"))
        with open(os.devnull, "w") as f, redirect_stdout(f):#dont print that stuff
            if algo == "SADE":
                solutions, _ = _main_DE(KS_dict, XYZ_target, illuminant, K_inst, loss_threshold, num_islands=16, pop_size=pop_size, optimized_params=params)
            else:
                solutions, _ = _main_PSO(KS_dict, XYZ_target, illuminant, K_inst, loss_threshold, num_islands=16, pop_size=pop_size, optimized_params=params)
        end_time = time.perf_counter()
        execution_time = end_time - start_time
        if len(solutions) <= 1:
            with open(os.devnull, "w") as f, redirect_stdout(f):
                # if we only get 1 sol it usually that means it did not find a match below threshold
                v = _additional_metrics(suitable_combinations_dict=solutions,
                    XYZ_target=XYZ_target, 
                    DE00_limit=loss_threshold, 
                    illuminant=illuminant, 
                    mixture_weight_in_gram=(1), 
                    scale_error_in_gram=0.00075,
                    var_weight = 1,
                    cii_weight = 0,	
                    mi_weight = 0,
                    K_inst = K_inst)

            if v[0] > loss_threshold:
                raise optuna.TrialPruned() 
        return len(solutions) if solutions else 0, execution_time # we simply need as many solutions as possible

    study = optuna.create_study(directions=["maximize","minimize"], sampler=optuna.samplers.TPESampler(seed=42))# uses tree-structured parzen estimator TPE
    study.optimize(objective, n_trials=15) # n_trials should me more like 30 to 50+
    best_trials = study.best_trials  
    
    def minmax_normalize(values):
        """ Minmax normalization to the range [0,1]. See reference page 64.

        References: 
            - J. Han, Data mining, Fourth edition. Cambridge, MA, United States: Morgan Kaufmann Publishers, an imprint of Elsevier, 2023.
        """
        return (values - np.min(values)) / (np.max(values) - np.min(values) + 1e-12) # min-max normalization

    obj1_values = np.array([trial.values[0] for trial in best_trials])
    obj2_values = np.array([trial.values[1] for trial in best_trials])
    combined_scores = (0.6 * minmax_normalize(obj1_values)) + (0.4 * (1.0 - minmax_normalize(obj2_values))) #  we weigh the two objectives in this ratio; we use minmax normalization to make both objectives comparable. A good score is in reference to the other scores of that metric and not absolute, because time and num. of solutions are different units.
    best_index = np.argmax(combined_scores)
    best_trial = best_trials[best_index]

    logger.debug(f"\nOptimized Parameters with best_value of {best_trial.values}:")
    for param_name, value in best_trial.params.items():
        logger.debug(f" - {param_name}: {value}")

    optimized_params_dict = best_trial.params
    optimized_pop_size = optimized_params_dict.pop("pop_size")

    return optimized_params_dict, int(optimized_pop_size)


def _pix2cm2(canvas_size_cm2: float, canvas_pix: int, pixels: int) -> float:
    """Converts pixel count to area in cm^2.

    Args:
        canvas_size_cm2 (float): The size of the canvas in cm^2.
        canvas_pix (int): Total number of pixels on the canvas.
        pixels (int): Number of pixels in the color zone.

    Returns:
        float: Area in cm^2 corresponding to the given pixels.
    """
    ppcm2 = canvas_pix / canvas_size_cm2 #pixel per cm2
    canvas_area = pixels/ppcm2 #cm^2 from pixels of this colorzone
    return canvas_area

def _area_to_weight(paint_area: float, material: str) -> int:
    """Converts area to paint weight based on the material type and experimental values.

    Args:
        paint_area (float): Area in cm^2 to be painted.
        material (str): Material type (either "Acrylic" or "Oil").

    Returns:
        int: Required weight in dezigram (tenths of a gram).

    Raises:
        ValueError: If the material is not "Acrylic" or "Oil".
    """
    if material == "Acrylic":
        # How much weight to cover 1 cm^2? -> approx. 1/15 dezigram
        weight_dezigram = int(np.ceil(paint_area / 15))
    elif material == "Oil":
        weight_dezigram = int(np.ceil(paint_area / 90))
    else:
        raise ValueError("The material should be Acrylic or Oil.")
    return weight_dezigram

def _unmix(XYZ_target: List[int], KS_dict_in: Dict[str, Dict[str, np.ndarray]], illuminant: str = None, K_inst: float = None, DE00_limit: float = None) -> Tuple[float, Dict[str, float], str, float]:
    """Unmixes RGB target colors to calculate the best match in concentrations.

    Args:
        XYZ_target (List[int]): Target RGB color values.
        KS_dict_in (Dict[str, Dict[str, np.ndarray]]): Dictionary containing K and S values for colorants.
        illuminant (str): The scene illuminant.
        K_inst (float): Define if you want model SPIN = 1, SPEX = 0, or inbetween.
        DE00_limit (float): The tolerance for the loss.

    Returns:
        Tuple[float, Dict[str, float], str, float]: Color difference value and dictionary of best-fit concentrations and the tristimulus result of that mixture.
    """
    def unmix_objective(x, XYZ_target, KS_dict_in, illuminant, K_inst):
        # Normalize x so that the sum of all concentrations equals 1
        normalized_x = x / (np.sum(x) + EPSILON) #RuntimeWarning: invalid value encountered in divide
        Lab_1 = XYZ_to_Lab(mix_XYZ(normalized_x, KS_dict_in, illuminant, K_inst), illuminant)
        Lab_2 = XYZ_to_Lab(XYZ_target, illuminant)
        DE00 = delta_e_2000(Lab_1, Lab_2)
        global TRUE_LEDGER
        TRUE_LEDGER["total_calls"] += 1
        return DE00

    def objective(x, XYZ_target, KS_dict_in, illuminant, K_inst, DE00_limit):
        loss = unmix_objective(x, XYZ_target, KS_dict_in, illuminant, K_inst)
        my_result['nfev'] += 1
        my_result['fun'] = loss
        my_result['x'] = x
        if loss <= DE00_limit: raise RuntimeError("Target hit.")
        return loss

    my_result = {'fun': float('inf'),'x': None,'nfev': 0}
    N = len(KS_dict_in)
    num_guesses = 5  # what popsize=0.01 trick used for DE method
    rng = np.random.default_rng(42)
    random_guesses = rng.uniform(0.01, 1.0, size=(num_guesses, N))
    random_guesses /= random_guesses.sum(axis=1, keepdims=True)  # normalize to sum to 1
    losses = [unmix_objective(guess, XYZ_target, KS_dict_in, illuminant, K_inst) for guess in random_guesses]
    best_x0 = random_guesses[np.argmin(losses)]
    bounds = [(0, 1) for _ in range(N)]
    #best_x0 = [1/N] * N
    try:
        result = minimize(objective,
                            best_x0,
                            args=(XYZ_target, KS_dict_in, illuminant, K_inst, DE00_limit),
                            method='L-BFGS-B', 
                            bounds=bounds,
                            options={
                                'ftol': 1e-3,  # stop if loss doesn't improve
                                'maxiter': 25   # cap it
                            }
                        )
        # if it finishes naturally, get final optimized states
        my_result['fun'] = result.fun
        my_result['x'] = result.x
        my_result['nfev'] = result.nfev
    except RuntimeError: pass # if we hit the tolerance 

    normalized_result_x = my_result['x'] / (np.sum(my_result['x']) + EPSILON) # normalize the result to 1
    out_dict = dict(zip(list(KS_dict_in.keys()), normalized_result_x))
    final_XYZ = mix_XYZ(normalized_result_x, KS_dict_in, illuminant, K_inst)
    return my_result['fun'], out_dict, final_XYZ, my_result['nfev']

def mix_XYZ(concentration_list: List[float], KS_dict_in: Dict[str, Dict[str, np.ndarray]], illuminant: str, K_inst: float = None) -> np.ndarray:
    """Combine the K, S, K1 and K2 values for different colorants according to their concentrations.

    Args:
        concentration_list (List[float]): List of concentrations for each colorant.
        KS_dict_in (Dict[str, Dict[str, np.ndarray]]): Dictionary containing K and S values for colorants.
        illuminant (str): The scene illuminant.
        K_inst (float): Define if you want model SPIN = 1, SPEX = 0, or inbetween

    Returns:
        np.ndarray: XYZ value of the mixture.
    """
    def saunderson_combination(K1_list, K2_list, concentrations):
        K1_combined = np.zeros_like(K1_list[0])
        K2_combined = np.zeros_like(K2_list[0])

        for K1, K2, c in zip(K1_list, K2_list, concentrations):
            K1_combined += c * np.array(K1)
            K2_combined += c * np.array(K2)

        return K1_combined, K2_combined  

    def kubelka_munk_combination(
        K_list: List[np.ndarray], S_list: List[np.ndarray], concentrations: List[float]
    ) -> Tuple[np.ndarray, np.ndarray]:
        """Combine the K and S values for different colorants.

        Args:
            K_list (List[np.ndarray]): List of absorption coefficients for each colorant.
            S_list (List[np.ndarray]): List of scattering coefficients for each colorant.
            concentrations (List[float]): List of concentrations for each colorant.

        Returns:
            Tuple[np.ndarray, np.ndarray]: Combined K and S values.
        """
        # Initialize combined K and S with zeros
        K_combined = np.zeros_like(K_list[0])
        S_combined = np.zeros_like(S_list[0])

        # Iterate over each colorant and its concentration
        for K, S, c in zip(K_list, S_list, concentrations):
            K_combined += c * np.array(K)
            S_combined += c * np.array(S)

        return K_combined, S_combined

    K_list = [data['K_value'] for data in KS_dict_in.values()]
    S_list = [data['S_value'] for data in KS_dict_in.values()]
    K1_list = [data['K1'] for data in KS_dict_in.values()]
    K2_list = [data['K2'] for data in KS_dict_in.values()]
    K_combined, S_combined = kubelka_munk_combination(K_list, S_list, concentration_list)
    K1_combined, K2_combined = saunderson_combination(K1_list, K2_list, concentration_list)

    XYZ = SD_to_XYZ(KS_to_SD(K_combined, S_combined, K1_combined, K2_combined, K_inst), illuminant)  
    return np.array(XYZ)

def _CII_DE00(suitable_combinations_dict: Dict, illuminant: str, envs: List[str]) -> Dict:
    """Calculate the color inconstancy index for the list of potential solutions.

    Args:
        suitable_combinations_dict (Dict): Dictionary of potential solutions
        illuminant (str): Scene illuminant
        envs (List[str]): List of lighting environments to evaluate

    Returns:
        Dict: Dictionary of potential solutions with appended CII score
    
    References:
        - R. S. Burns, Billmeyer and Saltzmann’s Principles of Color Technology, 4th. Wiley, 2019, isbn: 978-1-119-36722-2. Page 165
    """
    logger.debug("------------------Calculate CII------------------")
    for k1, v1 in suitable_combinations_dict.items():
        logger.debug(f"Check combination: {k1}")
        envs_weight_list = []
        lab_ref = XYZ_to_Lab(v1['xyz'], illuminant) #v1[2] is the final_XYZ of the mixture
        for k in envs:
            if k != illuminant:
                lab_test = XYZ_to_Lab(ChromAdapt_XYZ(v1['xyz'], illuminant, k), k) 
                logger.debug(f"\tmixture Lab:{ np.round(lab_ref,4) }; mixture with CAT ({str(illuminant)}->{str(k)}):{ np.round(lab_test,4)}")
                diff_LCH = DE00_LCH(lab_ref, lab_test)
                CII_DE00 = abs(diff_LCH[2]) # billmeyer page 165
                logger.debug(f"\tdelta_H_00: {CII_DE00}")
                envs_weight_list.append(CII_DE00)

        weights = [v[0] if isinstance(v, (list, tuple)) and v else v for v in envs.values()]
        CII_DE00 = (np.sum(envs_weight_list))/(np.sum(weights))
        suitable_combinations_dict[k1]['cii'] = CII_DE00
    
    logger.debug("-------------------------------------------------")
    return suitable_combinations_dict # with appended process variablity for each mixture

def _process_variability(suitable_combinations_dict: Dict, mixture_weight_in_gram: float, scale_error_in_gram: float, illuminant: str, XYZ_target: List[float], K_inst:float) -> Dict:
    """Calculate the process variability for the list of potential solutions. The process variability is the error after reproducing the potential mixtures with a scale of given accuracy. 

    Args:
        suitable_combinations_dict (Dict): Dictionary of potential solutions
        mixture_weight_in_gram (float): The amount of paint to mix
        scale_error_in_gram (float): The accuracy of the scale
        illuminant (str): Scene illuminant
        XYZ_target (List[float]): The target color, required for DE00 calculation
        K_inst (float): The measurement geometry

    Returns:
        Dict: Dictionary of potential solutions with appended PV score

    References:
        - R. S. Burns, Billmeyer and Saltzmann’s Principles of Color Technology, 4th. Wiley, 2019, isbn: 978-1-119-36722-2. 
    """
    logger.debug("----------Calculate Process Variability----------")
    for k, v in suitable_combinations_dict.items():
        logger.debug(f"Check combination: {k}")
        DE00_variablity_list = []
        residual = []
        np.random.seed(42) # for reprod.
        for i in range(200):
            color_weights = np.array(list((v['recipe'].values())))*mixture_weight_in_gram
            noisy_list = np.clip(list(np.random.normal(loc=color_weights, scale=scale_error_in_gram)), 0, None)  #scale is std. deviation
            noisy_list_unity = (noisy_list / noisy_list.sum()).tolist()
            Lab_1 = XYZ_to_Lab(mix_XYZ(noisy_list_unity, v['comb_dict'], illuminant, K_inst), illuminant)
            Lab_2 = XYZ_to_Lab(XYZ_target, illuminant)
            DE00_variablity = delta_e_2000(Lab_1, Lab_2)
            DE00_variablity_list.append(DE00_variablity)
            res = (noisy_list / noisy_list.sum()) - (color_weights/ color_weights.sum())
            residual.append(res)
        
        suitable_combinations_dict[k]['process_variability'] = [(np.mean(DE00_variablity_list) - suitable_combinations_dict[k]['loss']), np.std(DE00_variablity_list)]
        logger.debug(f"\tDE00: { np.mean(DE00_variablity_list)} pm { np.std(DE00_variablity_list)}; spectral residuals: { np.mean(residual)} pm {np.std(residual)}")
    
    logger.debug("-------------------------------------------------")
    return suitable_combinations_dict  # with appended process variablity for each mixture

def _metameric_index(suitable_combinations_dict: Dict, illuminant: str, envs: List[str], XYZ_target: List[float], K_inst: int) -> Dict:
    """Calculate the metameric index for the list of potential solutions.

    Args:
        suitable_combinations_dict (Dict): Dictionary of potential solutions
        illuminant (str): Scene illuminant
        envs (List[str]): List of lighting environments to evaluate
        XYZ_target (List[float]): The target color, required for DE00 calculation
        K_inst (int): The measurement geometry

    Returns:
        Dict: Dictionary of potential solutions with appended MI score

    References:
        - R. S. Burns, Billmeyer and Saltzmann’s Principles of Color Technology, 4th. Wiley, 2019, isbn: 978-1-119-36722-2. 
    """
    logger.debug("------------Calculate Metameric Index------------")
    for k1, v1 in suitable_combinations_dict.items():
        logger.debug(f"Check combination: {k1}")
        if v1['loss'] < 0.01:  # only for metameric match
            envs_weight_list = []
            for k in envs:
                if k == illuminant:
                    Lab_1 = XYZ_to_Lab(mix_XYZ(list(v1['recipe'].values()), v1['comb_dict'], illuminant, K_inst), illuminant)
                    Lab_2 = XYZ_to_Lab(XYZ_target, illuminant)
                    env_DE00_batch = delta_e_2000(Lab_1, Lab_2)				
                    envs_weight_list.append(envs[illuminant][-1] * env_DE00_batch)
                    logger.debug(f"\tDE00 batch reference ({ str(k)}):{ env_DE00_batch };Lab_1:{ np.round(Lab_1, 2)} for target { np.round(Lab_2, 2)}")
                else:  # k != illuminant
                    Lab_1 = XYZ_to_Lab(mix_XYZ(list(v1['recipe'].values()), v1['comb_dict'], k, K_inst), k)
                    Lab_2 = XYZ_to_Lab(ChromAdapt_XYZ(XYZ_target, illuminant, k), k)
                    env_DE00_test = delta_e_2000(Lab_1, Lab_2)	
                    logger.debug(f"\tDE00 batch test ({ str(k)}):{ env_DE00_test};Lab_1:{ np.round(Lab_1, 2)} for target { np.round(Lab_2, 2)}")
                    envs_weight_list.append(envs[k][-1] * env_DE00_test)
            
            weights = [v[0] if isinstance(v, (list, tuple)) and v else v for v in envs.values()]
            MI_w_DE00 = (np.sum(envs_weight_list)) / (np.sum(weights))
            suitable_combinations_dict[k1]['metameric_index'] = MI_w_DE00
            logger.debug(f"\tMI_w_DE00:{ MI_w_DE00}")
        else:  # parameric match
            logger.debug("\tThis is a parameric match.")
            envs_weight_list = []
            for k in envs:
                if k == illuminant:
                    Lab_1 = XYZ_to_Lab(v1['xyz'], illuminant)
                    Lab_2 = XYZ_to_Lab(XYZ_target, illuminant)
                    env_DE00_batch = delta_e_2000(Lab_1, Lab_2)	
                    envs_weight_list.append(envs[illuminant][-1] * env_DE00_batch)
                    logger.debug(f"\tDE00 batch reference ({ str(k)}):{ env_DE00_batch};Lab_1:{ np.round(Lab_1, 2)} for target { np.round(Lab_2, 2)}")
                else:
                    # CIE recommended method of correction for parameric matches
                    # target at primary lighting	
                    XYZ_std_ref = XYZ_target
                    # batch at primary illuminant
                    XYZ_bat_ref = mix_XYZ(list(v1['recipe'].values()), v1['comb_dict'], illuminant, K_inst)
                    # batch at secondary illuminant
                    XYZ_bat_test = mix_XYZ(list(v1['recipe'].values()), v1['comb_dict'], k, K_inst)
                    # corrected batch at secondary illuminant
                    XYZ_cor_bat_test = XYZ_bat_test * ((XYZ_std_ref) / (XYZ_bat_ref))
                    # calc de00
                    Lab_1 = XYZ_to_Lab(XYZ_cor_bat_test, k)
                    Lab_2 = XYZ_to_Lab(ChromAdapt_XYZ(XYZ_target, illuminant, k), k)
                    env_DE00_test = delta_e_2000(Lab_1, Lab_2)
                    logger.debug(f"\tDE00 batch test ({ str(k)}):{ env_DE00_test}; Lab_1 (CIE cor.):{ np.round(Lab_1, 2)} for target { np.round(Lab_2, 2)}")
                    envs_weight_list.append(envs[k][-1] * env_DE00_test)

            weights = [v[0] if isinstance(v, (list, tuple)) and v else v for v in envs.values()]
            env_w_DE00 = [v[-1] if isinstance(v, (list, tuple)) and v else v for v in envs.values()]
            MI_w_DE00 = (np.sum(envs_weight_list)) / (np.sum(weights))
            suitable_combinations_dict[k1]['metameric_index'] = MI_w_DE00
            logger.debug(f"\tMI_w_DE00:{ MI_w_DE00}")
    
    logger.debug("-------------------------------------------------")# end MI

    return suitable_combinations_dict

def _unmix_filtered(XYZ_target: List[int], KS_dict_in: Dict[str, Dict[str, np.ndarray]], DE00_limit: float, illuminant: str = None, mixture_weight_in_gram: float = None, scale_error_in_gram: float = None,var_weight: float = None,cii_weight: float = None, mi_weight: float = None, K_inst: float = None, gradient: bool = False) -> Tuple[float, Dict[str, float]]:
    """Unmixes RGB target colors to calculate the best match in concentrations.

    Args:
        XYZ_target (List[int]): Target color in sRGB space.
        KS_dict_in (Dict[str, Dict[str, np.ndarray]]): Colorant characterization database containing K and S values.
        DE00_limit (float): Allowed CIEDE2000 color difference.
        illuminant (str): Scene illuminant
        mixture_weight_in_gram (float): Total mass required for mixture in grams.
        scale_error_in_gram (float): Process error for scale.
        var_weight (float): Weighting factor for process variability.
        cii_weight (float): Weighting factor for color inconstancy index.
        mi_weight (float): Weighting factor for metameric index.
        K_inst (float): Define if you want model SPIN = 1, SPEX = 0, or inbetween.

    Returns:
        Tuple[float, Dict[str, float]]: Error value and dictionary of best-fit concentrations.	
    """
    def inspect_dict_types(d, XYZ_target):
        # automatically detect if its a filtered dict or standard
        k, v = next(iter(d.items())) # grap first kv pair
        if isinstance(v, list):
            logger.debug("This is a filtered dict.")
            selected_value = next((v for k, v in d.items() if np.array_equal(ChromAdapt_XYZ(sRGB_to_XYZ(HEX_to_sRGB(k)), "D65", illuminant), XYZ_target)), None)
            if selected_value is None: raise ValueError(f"Target mismatch: {XYZ_target} not found in dictionary.")
            return selected_value, True
        elif isinstance(v, dict):#perfect, nothing changes
            logger.debug("This is a regular KS_dict.")
            colors = list(d.values())
            keys = list(d.keys())
            combinations_list = []
            for r in range(1, len(colors) + 1):
                combs = itertools.combinations(range(len(colors)), r) # Generate combinations of length r
                for comb in combs:
                    comb_dict = {keys[i]: colors[i] for i in comb}
                    combinations_list.append(comb_dict)
            return combinations_list, False
        else:
            raise ValueError(f"Unknown dictionary structure.")

    combinations_list, type_filtered = inspect_dict_types(KS_dict_in, XYZ_target)  

    # Interate all combinations from the shortest combination and escalate
    suitable_combinations_dict = {}
    flag = False
    DE00_init = 1000 # just anything is fine for the start
    smallest_combinations_dict = {}
    nfev_sum = 0
    logger.debug(f"Target Value: { np.round(XYZ_to_sRGB(XYZ_target, illuminant),2)}")
    logger.debug("--------------Finding Smallest Sets--------------")
    for index, comb_dict in enumerate(combinations_list):
        
        if gradient == False:
            fun, out_dict, final_XYZ, nfev = _unmix(XYZ_target, 
                            combinations_list[index],
                            illuminant,
                            K_inst,
                            DE00_limit)
        else:
            #res.x, res.fun, res.nfev, out_dict, final_XYZ,
            _, fun, nfev, out_dict, final_XYZ = _unmix_jax_gradient_bfgs(XYZ_target, 
                            combinations_list[index],
                            illuminant,
                            K_inst,
                            DE00_limit)    

        nfev_sum += nfev
        # at how many colorants have we found a match?
        try:
            first_key = list(suitable_combinations_dict.keys())[0]
            first_target = suitable_combinations_dict[first_key]['recipe']
            baseline_count = len(first_target) if isinstance(first_target, dict) else 0
        except (IndexError, KeyError):
            baseline_count = 0

        # if we found a match and (no increase in colorant count or last combination):
        if (flag == True) and ((0 < baseline_count < len(comb_dict)) or (index == len(combinations_list) - 1)):
            v = _additional_metrics(suitable_combinations_dict=suitable_combinations_dict,
                        XYZ_target=XYZ_target, 
                        DE00_limit=DE00_limit, 
                        illuminant=illuminant, 
                        mixture_weight_in_gram=mixture_weight_in_gram, 
                        scale_error_in_gram=scale_error_in_gram,
                        var_weight = var_weight,
                        cii_weight = cii_weight,	
                        mi_weight = mi_weight,
                        K_inst = K_inst)

            return v, nfev_sum, len(suitable_combinations_dict)

        if (type_filtered == False) and (len(comb_dict) > 4):
            logger.debug("Could not find a suitable combination of <5 colors. Selected smallest found DE00 for primary illuminant.")
            break

        if (type_filtered == False) and (len(comb_dict) == len(KS_dict_in)):
            # if we dont filter but the input dict is small
            break

        # if we find a match, we contine at that number of colorants
        if fun <= DE00_limit:
            suitable_combinations_dict[str(comb_dict.keys())] = {'loss': fun, 'recipe': out_dict, 'xyz': final_XYZ, 'comb_dict': comb_dict, }
            flag = True
            logger.debug(f'Below Limit C {len(suitable_combinations_dict)}, DE00: {"{:.4f}".format(fun)}, XYZ {str(np.round(final_XYZ,2))}, {str(out_dict)}')

        if fun < DE00_init:
            smallest_combinations_dict[str(comb_dict.keys())] = {'loss': fun, 'recipe': out_dict, 'xyz': final_XYZ, 'comb_dict': comb_dict}
            DE00_init = fun
            if fun > DE00_limit:
                logger.debug(f'New Lowest C {len(smallest_combinations_dict)}, DE00: {"{:.4f}".format(fun)}, XYZ {str(np.round(final_XYZ,2))}, {str(out_dict.keys())},')

    # if we dont find a match
    logger.debug("Could not find a suitable combination.")
    k, v = min(smallest_combinations_dict.items(), key=lambda kv: kv[1]['loss'])# select kv with smallest fun 
    #smallest_kv = {k: v}
    suitable_combinations_dict = {k: v}		
    
    v = _additional_metrics(suitable_combinations_dict=suitable_combinations_dict,
                XYZ_target=XYZ_target, 
                DE00_limit=DE00_limit, 
                illuminant=illuminant, 
                mixture_weight_in_gram=mixture_weight_in_gram, 
                scale_error_in_gram=scale_error_in_gram,
                var_weight = var_weight,
                cii_weight = cii_weight,	
                mi_weight = mi_weight,
                K_inst = K_inst)

    return v, nfev_sum, len(suitable_combinations_dict)