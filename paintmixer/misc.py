"""
AI Tool Usage Disclaimer: In part, AI-based tools were used to assist during the implementation of this codebase for occasional debugging and questions related to basic syntax and usage of native and third-party functions. AI was used to create boilerplate docstrings from the type hints. All code has been reviewed, and tested line-by-line by the author. The author considers this usage as minor, similar to using search engines and package documentation.

This module contains miscellaneous functions used to evaluate and visualize the color formulation system's performance.
"""

from paintmixer.utils import *
from paintmixer.unmix import mix_XYZ, calc_results_unmix

# utils
import os # for data import/export
import numpy as np # for everything
from typing import Any, List, Tuple, Dict, Union # for type hints
import pandas as pd
import time
from scipy.optimize import differential_evolution # for unmix version
import itertools
import matplotlib.pyplot as plt # for visualization
from matplotlib.path import Path # for chromaticity diagram
from scipy.spatial import ConvexHull # for gamut plots
from scipy.optimize import curve_fit # for chisq plot
from scipy import stats # for eval

try:
    from PIL import Image #NEW: used to find the representative color palette
    HAS_GAMUT_PACKAGES = True
except ImportError:
    HAS_GAMUT_PACKAGES = False
    ImportError_txt = "Missing dependencies. Please install them via: pip install \".[gamut]\""



# DATA

# at 19.8 C^°, tared between reading using a 2c coin (spec weight 3.06grams). place in the middle of weighing plate, no draft, 
# {'mean': 3.054233333333334, 'std_1sigma': 0.0007608474807009883} 
repeatability_scale_b1 = [3.055, 3.055, 3.054, 3.054, 3.054, 3.056, 3.055, 3.054, 3.054, 3.054, 3.055, 3.054, 3.053, 3.053, 3.055, 3.055, 3.054, 3.054, 3.053, 3.055, 3.055, 3.053, 3.054, 3.053, 3.054, 3.054, 3.055, 3.054, 3.055, 3.054]

# used 0.882gram weighing pan (tared it) plus 5 euro note {'mean': 0.7340312499999999, 'std_1sigma': 0.0006839396446324784} 1.6160312499999998
repeatability_scale_b2 = [0.735, 0.734, 0.735, 0.735, 0.735, 0.735, 0.735, 0.734, 0.733, 0.733, 0.734, 0.734, 0.733, 0.734, 0.734, 0.735, 0.734, 0.735, 0.734, 0.734, 0.734, 0.734, 0.734, 0.734, 0.734, 0.734, 0.734, 0.733, 0.733, 0.733, 0.733, 0.734]

# 20c {'mean': 0.06693333333333333, 'std_1sigma': 0.0005734883511361756}
repeatability_scale_b3 = [0.066, 0.068, 0.066, 0.067, 0.067, 0.067, 0.067, 0.067, 0.066, 0.066, 0.068, 0.067, 0.067, 0.067, 0.067, 0.067, 0.068, 0.067, 0.067, 0.067, 0.067, 0.066, 0.067, 0.067, 0.068, 0.067, 0.067, 0.066, 0.067, 0.067]

datacolor_sRGB = np.array([[249,242,238],[202,198,195],[161,157,154],[122,118,116],[80,80,78],[43,41,43],[0,27,159],[192,75,145],[245,205,0],[186,26,51],[57,146,64],[25,55,135],[222,118,32],[58,88,159],[195,79,95],[83,58,106],[157,188,54],[238,158,25],[98,187,166],[126,125,174],[82,106,60],[87,120,155],[197,145,125],[112,76,60]])
datacolor_HEX = [sRGB_to_HEX(rgbval) for rgbval in datacolor_sRGB]

# FUNCTIONS

def dataset_comparison_toHEX_verification(meas_path: str = None, hex_list: List[str] = None, illuminant: str = None):
    """
    Compare measurements of patches from color formulations to their target values.

    Args:
        meas_path (str): Path for the measurement .csv file.
        hex_list (List[str]): List of colorimetric targets in hex notation. Could also be in XYZ in range [0,1]
        illuminant (str): Primary illuminant used for formulation.

    Examples:
        >>> hex_list=["#8594b1","#909db7","#93a4b3","#a2a4b8","#a4b1b4","#b1afb9","#b3bcb9","#c3bdc2","#bbc7b8"]
        >>> dataset_comparison_toHEX_verification(meas_path="paintmixer/paintmixer_data/acrylic_eval_compare_patches_mtn.csv", hex_list=hex_list, illuminant="D65")
    """
    df_meas1 = pd.read_csv(meas_path)  
    df_meas1.fillna(0, inplace=True) # replace nan with 0

    if not isinstance(hex_list[0], str):
        # input XYZ in range 0-1 please
        Lab_list = [XYZ_to_Lab(ChromAdapt_XYZ(xyzval, "D65", illuminant), illuminant) for xyzval in hex_list]
        XYZ_list = hex_list
    else:
        Lab_list = [XYZ_to_Lab(ChromAdapt_XYZ(sRGB_to_XYZ(HEX_to_sRGB(hexval)), "D65", illuminant), illuminant) for hexval in hex_list]
        XYZ_list = [ChromAdapt_XYZ(sRGB_to_XYZ(HEX_to_sRGB(hexval)), "D65", illuminant) for hexval in hex_list]
    Lab_list = [XYZ_to_Lab(x, illuminant) for x in XYZ_list][::-1]
    Lab_diff = []
    de00_array = []
    xyz_meas_arr = []
    de00_LCH_array = []
    
    for i in range(len(df_meas1)):
        XYZ_1 = SD_to_XYZ(df_meas1.iloc[i]["spectrum-400nm":"spectrum-700nm"].to_numpy(), illuminant)
        Lab_1 = XYZ_to_Lab(XYZ_1, illuminant)
        de00 = delta_e_2000(Lab_1, Lab_list[i])
        de00_LCH = DE00_LCH(Lab_list[i], Lab_1)# target, meas
        de00_array.append(de00)
        de00_LCH_array.append(de00_LCH)
        xyz_meas_arr.append(XYZ_1)
        Lab_diff.append([Lab_1[0]-Lab_list[i][0], Lab_1[1]-Lab_list[i][1], Lab_1[2]-Lab_list[i][2]])
        print("Lab_meas:", Lab_1, "Lab_hex:", Lab_list[i], "DE00:", de00)
    
    dataset_quality_verification_plot(xyz_meas_arr[::-1],XYZ_list, de00_array, illuminant, "hex values", "measurements")
    # Print the results
    print("Mean DE00:", np.mean(de00_array))
    print("Median DE00:", np.median(de00_array))
    print("Standard Deviation DE00:", np.std(de00_array))
    print("90th Percentile DE00:", np.percentile(de00_array, 90))
    print("---compared to meas_1, meas_2 is diff by:---")
    print("DE00_L:", np.mean(np.array(de00_LCH_array)[:, 0])," pm ", np.std(np.array(de00_LCH_array)[:, 0]))
    print("DE00_C:", np.mean(np.array(de00_LCH_array)[:, 1])," pm ", np.std(np.array(de00_LCH_array)[:, 1]))
    print("DE00_H:", np.mean(np.array(de00_LCH_array)[:, 2])," pm ", np.std(np.array(de00_LCH_array)[:, 2]))
    print("---compared to Lab_2, Lab_1 is diff by:---")
    print("Lab_L:", np.mean(np.array(Lab_diff)[:, 0])," pm ", np.std(np.array(Lab_diff)[:, 0]))
    print("Lab_a:", np.mean(np.array(Lab_diff)[:, 1])," pm ", np.std(np.array(Lab_diff)[:, 1]))
    print("Lab_b:", np.mean(np.array(Lab_diff)[:, 2])," pm ", np.std(np.array(Lab_diff)[:, 2]))

    return de00_array

def dataset_quality_verification_plot(XYZ_1: List[float], XYZ_2: List[float], de00: List[float], illuminant: str = None, name_1: str = None, name_2: str = None):
    """
    Plot the color difference in CIELAB color space.

    Args:
        XYZ_1 (List[float]): The XYZ values for comparison.
        XYZ_2 (List[float]): The XYZ values for comparison.
        de00 (List[float]): List of color differences between values.
        illuminant (str): Primary illuminant used for formulation.
        name_1 (str): What first XYZ value stand for.
        name_2 (str): What second XYZ value stand for.
    """
    sRGB_1 = [XYZ_to_sRGB(ChromAdapt_XYZ(x, illuminant, "D65"), illuminant) for x in XYZ_1]
    sRGB_2 = [XYZ_to_sRGB(ChromAdapt_XYZ(x, illuminant, "D65"), illuminant) for x in XYZ_2]
    Lab_1 = [XYZ_to_Lab(x, illuminant) for x in XYZ_1]
    Lab_2 = [XYZ_to_Lab(x, illuminant) for x in XYZ_2]

    # Compute vectors and lengths
    tx, ty, tz = np.array(Lab_2).T
    wx, wy, wz = np.array(Lab_1).T
    dx, dy, dz = wx - tx, wy - ty, wz - tz

    lengths = np.sqrt(dx**2 + dy**2 + dz**2)

    de00=np.array(de00)
    colors_rgba = np.where(de00 <= 1, 'green',
        np.where(de00 < 2, 'red', 'black'))

    # PLOT
    fig, axes = plt.subplots(1, 3, figsize=(24/2.54, 8/2.54), subplot_kw={"projection": "3d"})

    def draw(ax):
        ax.clear()
        ax.scatter(tz,ty,tx,color="#332288", marker="o",s=20, label=name_1)
        ax.quiver(tz, ty, tx, dz, dy, dx, colors=colors_rgba, length=1.0, linewidths=1.5, normalize=False)
        ax.scatter(wz,wy,wx,color="#332288", marker="^",s=20, label=name_2)

        ax.set_xlabel("b")
        ax.set_ylabel("a")
        ax.set_zlabel("L")
        ax.grid(True)

    views = [
        (90, -90),   # XY plane
        (0, 0),      # XZ plane
        (0, 90)      # YZ plane
    ]

    for ax, view in zip(axes, views):
        draw(ax)
        ax.view_init(elev=view[0], azim=view[1])
        ax.set_proj_type('ortho')

    # plt.title("DE00 Error in CIELAB")
    plt.tight_layout()
    plt.legend()
    plt.show()

def dataset_quality_verification(meas_path: str = None, KS_dict: dict=None, illuminant: str = None, exclude_black: bool = False):
    """
    Compare measurements of patches from color formulations to their formulation with a colorant database.

    Args:
        meas_path (str): Path for the measurement .csv file.
        KS_dict (dict): Colorant database to recalculate the patch's mixtures.
        illuminant (str): Primary illuminant used for formulation.

    Examples:
        >>> dataset_quality_verification(meas_path="paintmixer/paintmixer_data/Winsor_and_Newton_Professional_Acrylics.csv", KS_dict=KS_dict, illuminant="D65")
    """
    print("-------dataset_quality_verification()-------")
    df_meas = pd.read_csv(meas_path)   
    if exclude_black == True:   
        df_meas = df_meas[df_meas['Ivory_Black'] != 1].reset_index(drop=True) # remove black measurement from df
    
    df_meas.fillna(0, inplace=True) # replace nan with 0
    de00_array = []
    de00_LCH_array = []
    residual = []
    XYZ_original_arr = []
    XYZ_mixed_arr = []

    for i in range(len(df_meas)):
        XYZ_original = SD_to_XYZ(df_meas.iloc[i]["spectrum-400nm":"spectrum-700nm"].to_numpy(), illuminant)
        sd_original = df_meas.iloc[i]["spectrum-400nm":"spectrum-700nm"].to_numpy()

        concentrations = ((df_meas.iloc[i]["Titanium_White":].to_numpy()) / 100).astype(float)
        XYZ_mixed = mix_XYZ(concentrations, KS_dict, illuminant, 1)#K_inst temp var
        sd_mixed = mix_KS_to_SD(concentrations, KS_dict, illuminant)

        de00 = delta_e_2000(XYZ_to_Lab(XYZ_mixed, illuminant), XYZ_to_Lab(XYZ_original, illuminant))
        de00_LCH = DE00_LCH(XYZ_to_Lab(XYZ_mixed, illuminant), XYZ_to_Lab(XYZ_original, illuminant))
        de00_array.append(de00)
        de00_LCH_array.append(de00_LCH)
        XYZ_original_arr.append(XYZ_original)
        XYZ_mixed_arr.append(XYZ_mixed)
        residual.append(sd_mixed- sd_original)
        print("Lab_KSdict:", XYZ_to_Lab(XYZ_mixed, illuminant), "Lab_meas:", XYZ_to_Lab(XYZ_original, illuminant), "DE00:", de00, "DE00_LCH:", de00_LCH)

    # Print the results
    dataset_quality_verification_plot(XYZ_mixed_arr,XYZ_original_arr, de00_array, illuminant, "KS_dict mixed val", "measurements")

    print("------------------Summary-------------------")
    print("Mean DE00:", np.mean(de00_array))
    print("Median DE00:", np.median(de00_array))
    print("Standard Deviation DE00:", np.std(de00_array))
    print("90th Percentile DE00:", np.percentile(de00_array, 90))
    print("--------------------------------------------")
    print("DE00_L:", np.mean(np.array(de00_LCH_array)[:, 0])," pm ", np.std(np.array(de00_LCH_array)[:, 0]))
    print("DE00_C:", np.mean(np.array(de00_LCH_array)[:, 1])," pm ", np.std(np.array(de00_LCH_array)[:, 1]))
    print("DE00_H:", np.mean(np.array(de00_LCH_array)[:, 2])," pm ", np.std(np.array(de00_LCH_array)[:, 2]))
    print("--------------------------------------------")
    print("RMSE: ", np.sqrt(np.mean(residual)*np.mean(residual) + np.std(residual)*np.std(residual)))
    print("--------------------------------------------")
    print("Mean spectral residual:", np.mean(residual))
    print("Median spectral residual:", np.median(residual))
    print("Standard Deviation spectral residual:", np.std(residual))
    print("90th Percentile spectral residual:", np.percentile(residual, 90))
    print("--------------------------------------------")

def dataset_comparison_verification(meas_path1: str = None, meas_path2: str = None, illuminant: str = None):
    """
    Compare two sets of patches for identical targets from different calculations.

    Args:
        meas_path1 (str): Path for the measurement .csv file.
        meas_path2 (str): Path for the measurement .csv file.
        illuminant (str): Primary illuminant used for formulation.

    Examples:
        >>> dataset_comparison_verification(meas_path1="paintmixer/paintmixer_data/acrylic_validation_compare_patches_pm.csv", meas_path2="paintmixer/paintmixer_data/acrylic_validation_compare_patches_sl.csv", illuminant="D50")
    """

    print("------dataset_comparison_verification()------")
    df_meas1 = pd.read_csv(meas_path1)      
    df_meas1.fillna(0, inplace=True) # replace nan with 0
    df_meas2 = pd.read_csv(meas_path2)      
    df_meas2.fillna(0, inplace=True) # replace nan with 0
    de00_array = []
    de00_LCH_array = []
    residual = []
    Lab_diff = []
    XYZ_1_arr = []
    XYZ_2_arr = []

    for i in range(len(df_meas1)):
        SD_1 = df_meas1.iloc[i]["spectrum-400nm":"spectrum-700nm"].to_numpy()
        XYZ_1 = SD_to_XYZ(SD_1, illuminant)
        Lab_1 = XYZ_to_Lab(XYZ_1, illuminant)
        SD_2 = df_meas2.iloc[i]["spectrum-400nm":"spectrum-700nm"].to_numpy()
        XYZ_2 = SD_to_XYZ(SD_2, illuminant)
        Lab_2 = XYZ_to_Lab(XYZ_2, illuminant)

        de00 = delta_e_2000(Lab_1, Lab_2)
        de00_LCH = DE00_LCH(Lab_1, Lab_2)
        de00_array.append(de00)
        de00_LCH_array.append(de00_LCH)
        XYZ_1_arr.append(XYZ_1)
        XYZ_2_arr.append(XYZ_2)
        residual.append(SD_1 - SD_2)
        Lab_diff.append([Lab_1[0]-Lab_2[0], Lab_1[1]-Lab_2[1], Lab_1[2]-Lab_2[2]])
        print("Lab_1:", Lab_1, "Lab_2:", Lab_2, "DE00:", de00, "residual:", np.mean(SD_1 - SD_2))
    
    # Print the results
    dataset_quality_verification_plot(XYZ_1_arr, XYZ_2_arr, de00_array, illuminant, "meas_1", "meas_2")
    #print("Calculated parameters:", de00_array)
    print("------------------Summary-------------------")
    print("Mean DE00:", np.mean(de00_array))
    print("Median DE00:", np.median(de00_array))
    print("Standard Deviation DE00:", np.std(de00_array))
    print("90th Percentile DE00:", np.percentile(de00_array, 90))
    print("---compared to meas_1, meas_2 is diff by:---")
    print("DE00_L:", np.mean(np.array(de00_LCH_array)[:, 0])," pm ", np.std(np.array(de00_LCH_array)[:, 0]))
    print("DE00_C:", np.mean(np.array(de00_LCH_array)[:, 1])," pm ", np.std(np.array(de00_LCH_array)[:, 1]))
    print("DE00_H:", np.mean(np.array(de00_LCH_array)[:, 2])," pm ", np.std(np.array(de00_LCH_array)[:, 2]))
    print("---compared to Lab_2, Lab_1 is diff by:---")
    print("Lab_L:", np.mean(np.array(Lab_diff)[:, 0])," pm ", np.std(np.array(Lab_diff)[:, 0]))
    print("Lab_a:", np.mean(np.array(Lab_diff)[:, 1])," pm ", np.std(np.array(Lab_diff)[:, 1]))
    print("Lab_b:", np.mean(np.array(Lab_diff)[:, 2])," pm ", np.std(np.array(Lab_diff)[:, 2]))
    print("--------------------------------------------")
    print("RMSE: ", np.sqrt(np.mean(residual)*np.mean(residual) + np.std(residual)*np.std(residual)))
    print("--------------------------------------------")
    print("Mean spectral residual:", np.mean(residual))
    print("Median spectral residual:", np.median(residual))
    print("Standard Deviation spectral residual:", np.std(residual))
    print("90th Percentile spectral residual:", np.percentile(residual, 90))
    print("--------------------------------------------")

def calc_chroma(x_bar: List[float], y_bar: List[float], z_bar: List[float]) -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """
    Calculates chromaticity values from color matching functions (CMFs). The reference also is valid for the 2006 CMF that were derived from the LMS values

    Args:
        x_bar (List[float]): X-bar color matching function values.
        y_bar (List[float]): Y-bar color matching function values.
        z_bar (List[float]): Z-bar color matching function values.

    Returns:
        Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]: Chromaticity values for X, Y, Z, and Y normalization.
    
    References:
        - CVRL, 2025, CIE (2012) 2-deg “physiologically-relevant” xyz chromaticity coordinates, [Online]: http://www.cvrl.org/database/text/cienewxyz/cie2012xyzcc2.htm
    """
    xyz_sum = 0
    x_chroma = np.empty((len(x_bar), 0))
    y_chroma = np.empty((len(y_bar), 0))
    z_chroma = np.empty((len(z_bar), 0))
    Y_chroma = np.empty((len(z_bar), 0))

    for i in range(len(x_bar)):
        xyz_sum = x_bar[i] + y_bar[i] + z_bar[i]
        x_chroma = np.append(x_chroma, x_bar[i] / xyz_sum)
        y_chroma = np.append(y_chroma, y_bar[i] / xyz_sum)
        z_chroma = np.append(z_chroma, z_bar[i] / xyz_sum)
        Y_chroma = np.append(Y_chroma, (y_bar[i] / xyz_sum) * xyz_sum)
    
    return x_chroma, y_chroma, z_chroma, Y_chroma

def theory_plots(meas_path: str = None, meas_index: int = 0, illuminant: str = "D65"):
    """
    Visualize conversion from SD measurement to colorimetric equivalent value.

    References:
        - CIE 2022, CIE standard illuminant D50, International Commission on Illumination (CIE), Vienna, AT, DOI: 10.25039/CIE.DS.etgmuqt5
        - CIE 2019, CIE standard illuminant D65, International Commission on Illumination (CIE), Vienna, AT, DOI: 10.25039/CIE.DS.hjfjmt59
        - CIE 2019, Colour-matching functions of CIE 1931 standard colorimetric observer, International Commission on Illumination (CIE), Vienna, AT, DOI: 10.25039/CIE.DS.xvudnb9b
        - https://cie.co.at/data-tables

    Example:
        >>> theory_plots(meas_path="paintmixer/paintmixer_data/Winsor_and_Newton_Professional_Acrylics.csv", meas_index=17, illuminant="D50")
    """
    df_meas1 = pd.read_csv(meas_path)
    spectrum = df_meas1.iloc[meas_index]["spectrum-400nm":"spectrum-700nm"].to_numpy()

    if len(spectrum) != 31:
        raise ValueError("Spectrum must contain 31 values (from 400 to 700nm in 10nm steps).")

    # spectrum needs to be from 400 to 700nm in 10nm steps and D65
    # CIE standard observer functions 2 degree; just removed the ones not belonging to the needed wavelengths
    xbar = [0.01431000, 0.04351000, 0.13438000, 0.28390000, 0.34828000, 0.33620000, 0.29080000, 0.19536000, 0.09564000, 0.03201000, 0.00490000, 0.00930000, 0.06327000, 0.16550000, 0.29040000, 0.43344990, 0.59450000, 0.76210000, 0.91630000, 1.02630000, 1.06220000, 1.00260000, 0.85444990, 0.64240000, 0.44790000, 0.28350000, 0.16490000, 0.08740000, 0.04677000, 0.02270000, 0.01135916]
    ybar = [0.00039600, 0.00121000, 0.00400000, 0.01160000, 0.02300000, 0.03800000, 0.06000000, 0.09098000, 0.13902000, 0.20802000, 0.32300000, 0.50300000, 0.71000000, 0.86200000, 0.95400000, 0.99495010, 0.99500000, 0.95200000, 0.87000000, 0.75700000, 0.63100000, 0.50300000, 0.38100000, 0.26500000, 0.17500000, 0.10700000, 0.06100000, 0.03200000, 0.01700000, 0.00821000, 0.00410200]
    zbar = [0.06785001, 0.20740000, 0.64560000, 1.38560000, 1.74706000, 1.77211000, 1.66920000, 1.28764000, 0.81295010, 0.46518000, 0.27200000, 0.15820000, 0.07824999, 0.04216000, 0.02030000, 0.00875000, 0.00390000, 0.00210000, 0.00165000, 0.00110000, 0.00080000, 0.00034000, 0.00019000, 0.00005000, 0.00002000, 0.00000000, 0.00000000, 0.00000000, 0.00000000, 0.00000000, 0.00000000]
    sbar = [5.66498e-02, 2.33008e-01, 5.43618e-01, 8.02555e-01, 9.91020e-01, 9.55393e-01, 7.86704e-01, 6.46359e-01, 3.90333e-01, 2.11867e-01, 1.22839e-01, 6.08210e-02, 2.92033e-02, 1.26013e-02, 5.08900e-03, 1.95896e-03, 7.40174e-04, 2.81800e-04, 1.09454e-04, 4.39024e-05, 1.83459e-05, 8.03488e-06,         0,         0,         0,         0,         0,         0,         0,         0,         0]
    mbar = [2.26991e-03 ,8.79369e-03 ,2.16649e-02 ,3.94566e-02 ,6.47782e-02 ,8.70524e-02, 1.16272e-01 ,1.75893e-01 ,2.35754e-01 ,3.03630e-01 ,4.27764e-01 ,6.15520e-01, 8.16610e-01 ,9.35687e-01 ,9.95217e-01 ,9.77193e-01 ,9.17750e-01 ,8.13509e-01, 6.53274e-01 ,4.92599e-01 ,3.34429e-01 ,2.05273e-01 ,1.16641e-01 ,6.21120e-02, 3.14282e-02 ,1.54480e-02 ,7.30255e-03 ,3.43667e-03 ,1.63734e-03 ,7.61051e-04, 3.65317e-04]
    lbar = [0.00240836, 0.00872127 ,0.018448   ,0.0281877  ,0.0402563,  0.0498639, 0.0647164,  0.0994755  ,0.140145   ,0.191556   ,0.288959,   0.443683, 0.628561,   0.77063    ,0.881011   ,0.940198   ,0.981445,   0.999993, 0.969429,   0.927673   ,0.833982   ,0.705713   ,0.554224,   0.400711, 0.265784,   0.165141   ,0.0930085  ,0.0498661  ,0.025379,   0.0121701, 0.00589749]
    D65 = [0.827549, 0.914860, 0.934318, 0.866823, 1.048650, 1.170080, 1.178120, 1.148610, 1.159230, 1.088110, 1.093540, 1.078020, 1.047900, 1.076890, 1.044050, 1.040460, 1.000000, 0.963342, 0.957880, 0.886856, 0.900062, 0.895991, 0.876987, 0.832886, 0.836992, 0.800268, 0.802146, 0.822778, 0.782842, 0.697213, 0.716091]
    D50 = [0.493081,0.565128,0.600338,0.578175,0.748249,0.872472,0.906122,0.913681,0.951085,0.919627,0.957237,0.966133,0.9729,1.02099,1.00755,1.02317,1.00,0.97735,0.98918,0.934988,0.976878,0.992691,0.990415,0.957218,0.988572,0.956672,0.98898,1.03003,0.99133,0.873809,0.916035]
    wavelength = [400, 410, 420, 430, 440, 450, 460, 470, 480, 490, 500, 510, 520, 530, 540, 550, 560, 570, 580, 590, 600, 610, 620, 630, 640, 650, 660, 670, 680, 690, 700]

    L = []
    M = []
    S = []
    Xa = []
    Ya = []
    Za = []

    if illuminant == "D65":
        illuminant_var = D65
    else:
        illuminant_var = D50

    # convert spectrum to XYZ
    for i in range(len(spectrum)):
        Xa.append((1/(ybar[i] * illuminant_var[i])) * (xbar[i] * spectrum[i] * illuminant_var[i]))
        Ya.append((1/(ybar[i] * illuminant_var[i])) * (ybar[i] * spectrum[i] * illuminant_var[i]))
        Za.append((1/(ybar[i] * illuminant_var[i])) * (zbar[i] * spectrum[i] * illuminant_var[i]))
   
    for i in range(len(spectrum)):
        L.append(lbar[i] * spectrum[i] * illuminant_var[i])
        M.append(mbar[i] * spectrum[i] * illuminant_var[i])
        S.append(sbar[i] * spectrum[i] * illuminant_var[i])

    stimulus = []

    for i in range(len(spectrum)):
        stimulus.append(spectrum[i] * D65[i])

    plt.figure(figsize=(8/2.54, 12/2.54))
    plt.plot(wavelength, illuminant_var, color="black",linestyle=':', label=str(illuminant))
    plt.plot(wavelength, spectrum, color="black",linestyle='--', label="reflectance")
    plt.plot(wavelength, stimulus, color="gray", label="stimulus")
    plt.fill_between(wavelength, stimulus, color="gray", alpha=0.1)
    plt.title("Stimulus")
    plt.xlabel('wavelength in nm')
    plt.ylabel("relative power / reflectance factor")
    plt.xticks(rotation=45)
    plt.ylim(0, 1.2)
    plt.legend()
    plt.tight_layout()
    plt.show() 

    plt.figure(figsize=(8/2.54, 12/2.54))
    plt.plot(wavelength, sbar, color="blue", alpha=0.2, label="$\\bar{s}$")
    plt.plot(wavelength, mbar, color="green", alpha=0.2, label="$\\bar{m}$")
    plt.plot(wavelength, lbar, color="red", alpha=0.2, label="$\\bar{l}$")
    plt.plot(wavelength, stimulus, color="gray",linestyle='--', label="stimulus")
    plt.plot(wavelength, L, color="red")
    plt.fill_between(wavelength, L, color='red', alpha=0.1)
    plt.plot(wavelength, M, color="green")
    plt.fill_between(wavelength, M, color="green", alpha=0.1)
    plt.plot(wavelength, S, color="blue")
    plt.fill_between(wavelength, S, color="blue", alpha=0.1)
    plt.title("LMS")
    plt.xlabel('wavelength in nm')
    plt.ylabel("relative response")
    plt.xticks(rotation=45)
    plt.ylim(0, 1.2)
    plt.legend()
    plt.tight_layout()
    plt.show() 

    rgb_values = [XYZ_to_sRGB(SD_to_XYZ(spectrum, "D65"), illuminant)]
    print(rgb_values)

    global xbar_1nm
    global ybar_1nm
    global zbar_1nm
 
    # show rgb values from the bars and stars dataset
    xy_values = np.array([XYZ_to_xyY(sRGB_to_XYZ(rgb))[:2] for rgb in rgb_values])
    #outofgamut = np.array([XYZ_to_xyY(sRGB_to_XYZ(val))[:2] for val in rgb_values if val[0] < 0 or val[0] > 255 or val[1] < 0 or val[1] > 255 or val[2] < 0 or val[2] > 255])
    rgb_clipped = np.clip(rgb_values, a_min = 0, a_max = 255)
   
    # create locus and bg area
    x_chroma, y_chroma, z_chroma, Y_chroma = calc_chroma(xbar_1nm, ybar_1nm, zbar_1nm)
    XYZ_spectral = np.vstack((x_chroma, y_chroma, z_chroma)).T
    xy_spectral = XYZ_spectral[:, :2] / XYZ_spectral.sum(axis=1, keepdims=True)

    # RGB stuff
    rgb_space = np.array([
        [255, 0, 0],    # Red
        [0, 255, 0],    # Green
        [0, 0, 255],    # Blue
    ])
    rgb_space_values = np.array([XYZ_to_xyY(sRGB_to_XYZ(rgb2))[:2] for rgb2 in rgb_space])

    # Create a grid of points within the bounding box of the polygon
    x_min, y_min = xy_spectral.min(axis=0)
    x_max, y_max = xy_spectral.max(axis=0)
    x, y = np.meshgrid(np.linspace(x_min, x_max, 180), np.linspace(y_min, y_max, 180))
    points = np.vstack((x.ravel(), y.ravel())).T

    # Determine which points are inside the polygon
    path = Path(xy_spectral)
    mask = path.contains_points(points)
    inside_points = points[mask]

    # Generate colors for each point based on coordinates
    locus_colors = np.array([np.clip(XYZ_to_sRGB(xyY_to_XYZ(np.append(xy_val,xy_val[1])), illuminant), a_min = 0, a_max = 255) for xy_val in inside_points])

    # Plot the gradient within the polygon
    plt.figure(figsize=(10.59/2.54, 12/2.54)) # 10.59 is width scaled to height bc axis lims
    plt.grid(True,alpha=0.5,zorder=1)
    #plt.scatter(inside_points[:, 0], inside_points[:, 1], color=locus_colors / 255.0, marker='h', s=8,zorder=2, alpha=0.05)
    plt.scatter(xy_values[:, 0], xy_values[:, 1], color=rgb_clipped / 255.0,edgecolor='k', label='Measured Color',zorder=2)
    plt.fill(*xy_spectral.T, edgecolor='k', linewidth=2, fill=False,zorder=3)
    plt.fill(*rgb_space_values.T, label="sRGB Gamut", edgecolor='k', linewidth=1, fill=False,zorder=3)
    plt.xlabel('x')
    plt.ylabel('y')
    plt.title('CIE 1931 Chromaticity Diagram')
    plt.xlim(0, 0.75)
    plt.ylim(0, 0.85)
    plt.legend()
    plt.tight_layout()
    plt.show()

def calc_MCDM_CIEDE2000(meas_path: str = None, illuminant: str = None):
    """
    Calculate the mean color difference from the mean (MCDM) with DE00.

    Args:
        meas_path (str): Path to repeated measurements
        illuminant (str): Illuminant for calculation of colorimetric value.

    References:
        - Tol, P. 2021. “Colour Schemes.” Technical note SRON/EPS/TN/09-002 3.2. SRON. Available: https://sronpersonalpages.nl/~pault/data/colourschemes.pdf.

    Example:
        >>> calc_MCDM_CIEDE2000(meas_path="paintmixer/paintmixer_data/mcdm_shortterm.csv", illuminant="D50")
    """
    df_meas = pd.read_csv(meas_path)      
    df_meas.fillna(0, inplace=True) # replace nan with 0
    de00_array = []
    lab_mean = []

    for i in range(len(df_meas)):
        lab2= XYZ_to_Lab(SD_to_XYZ(df_meas.iloc[i]["spectrum-400nm":"spectrum-700nm"].to_numpy(), illuminant), illuminant)
        lab_mean.append(lab2)
    
    L_pts = [p[0] for p in lab_mean]
    a_pts = [p[1] for p in lab_mean]
    b_pts = [p[2] for p in lab_mean]

    mean_lab_value = np.array([np.mean(L_pts), np.mean(a_pts), np.mean(b_pts)])
  
    x_vals = range(len(df_meas))  # + 1 start at n = 1
    plotcolors = ['#CC6677', '#332288', '#DDCC77', '#117733', '#88CCEE', '#882255', '#44AA99', '#999933', '#AA4499'] # tol

    plt.figure(figsize=(16/2.54, 8/2.54))
    plt.scatter(x_vals, L_pts - L_pts[0], color=plotcolors[0], label="$\\Delta$ L", alpha=1)
    m, b = np.polyfit(x_vals, L_pts - L_pts[0], deg=1)
    x_line = np.linspace(0, len(df_meas), 30)
    y_line = m * x_line + b
    plt.plot(x_vals, y_line, color=plotcolors[0], alpha=0.5)

    plt.scatter(x_vals, a_pts - a_pts[0], color=plotcolors[1], label="$\\Delta$ a", alpha=1)
    m, b = np.polyfit(x_vals, a_pts - a_pts[0], deg=1)
    x_line = np.linspace(0, len(df_meas), 30)
    y_line = m * x_line + b
    plt.plot(x_vals, y_line, color=plotcolors[1], alpha=0.5)    

    plt.scatter(x_vals, b_pts - b_pts[0], color=plotcolors[3], label="$\\Delta$ b", alpha=1)
    m, b = np.polyfit(x_vals, b_pts - b_pts[0], deg=1)
    x_line = np.linspace(0, len(df_meas), 30)
    y_line = m * x_line + b
    plt.plot(x_vals, y_line, color=plotcolors[3], alpha=0.5)

    plt.title("Change in Color Coordinates from First Sample Measurement (" + str(illuminant) + ")")
    plt.xlabel('n')
    plt.ylabel("$\\Delta$ CIELAB")
    plt.xticks(rotation=45)
    plt.xticks(x_vals, [i + 1 for i in x_vals])
    plt.grid()
    plt.legend()
    plt.tight_layout()
    plt.show() 

    """
    # for ellipsoid
    # from scipy.stats import chi2
    scale = np.sqrt(chi2.ppf(0.95, df=3))
    fig = plt.figure()
    ax = fig.add_subplot(111, projection='3d')
    plot_confidence_ellipsoid(lab_mean, ax=ax, n_std=scale, alpha=0.15)
    """

    mean_lab_value = np.array([np.mean(L_pts), np.mean(a_pts), np.mean(b_pts)])

    for i in range(len(df_meas)):
        lab1 = XYZ_to_Lab(SD_to_XYZ(df_meas.iloc[i]["spectrum-400nm":"spectrum-700nm"].to_numpy(), illuminant), illuminant)
        de00 = delta_e_2000(lab1, mean_lab_value)
        de00_array.append(de00)
        print("CIELAB value:", lab1, ";mean CIELAB value:", lab2, ":DE00:", de00)
    
    de00_mean = np.mean(de00_array)
    median_value = np.median(de00_array)
    std_deviation = np.std(de00_array)
    percentile_90 = np.percentile(de00_array, 90)
    MCDM_DE00 = np.sum(de00_array)/len(df_meas) # its equivalent to np.mean(de00_array)

    fig = plt.figure(figsize=(5, 5))
    ax = fig.add_subplot(111, projection='3d')
    ax.scatter(b_pts - mean_lab_value[2], a_pts - mean_lab_value[1], L_pts- mean_lab_value[0], c='b', marker='o')   # points
    ax.set_xlabel('$\\Delta$ b')
    ax.set_ylabel('$\\Delta$ a')
    ax.set_zlabel('$\\Delta$ L')
    plt.title("Sample's Difference from the Mean in CIELAB Space\nwith MCDM_DE00: " + "{:.5f}".format(MCDM_DE00) + "(" + str(illuminant) + ")")
    plt.tight_layout()
    plt.show()

    # Print the results
    #print("Calculated parameters:", de00_array)
    print("Mean DE00:", de00_mean)
    print("Median DE00:", median_value)
    print("Standard Deviation DE00:", std_deviation)
    print("90th Percentile DE00:", percentile_90)
    print("MCDM_DE00:", MCDM_DE00)
    print("n:", len(df_meas))

    gen_var = np.linalg.det(np.cov(np.asarray(lab_mean), rowvar=False, bias=False)) #? not sure if this is right
    print("generalized sample variance:", gen_var)

def plot_eye_rods_cones():
    """
    Plot the rods and cones distribution in the human eye.

    References:
        - https://plotdigitizer.com/app
        - B. Wandell, Foundations of Vision. 1995. [Online]. Available: https://wandell.github.io/FOV-1995/chapter-3-the-photoreceptor-mosaic
        - Tol, P. 2021. “Colour Schemes.” Technical note SRON/EPS/TN/09-002 3.2. SRON. Available: https://sronpersonalpages.nl/~pault/data/colourschemes.pdf.
    """
    angle= [-70.0275414837293,-65.7300208225723,-59.8898138881715,-49.5316737151343,-39.8347107438017,-31.2396694214876,-19.898138881715,-15.2617147146178,-8.87051669034091,-5.45454545454545,-2.92010346720041,-1.81818181818181,-1.5702479338843,-1.04683868155992,-0.495867768595041,0.275475368026861,1.37741719395661,3.36088826833678,6.4628099173553,11.9559295906508,13.939400665031,13.939400665031,18.236921326188,19.5592353757748,23.0853927233988,31.6804340457128,38.6225828060434,44.4628099173554,49.3113014914773,53.3884297520661,60.509507360537,67.0523550490703,72.4517771823347,77.9614459581611]
    receptors=[0.0776962878578933,0.0559162860996975,0.0575915764584659,0.0559162860996975,0.0525653986086091,0.0475392207587527,0.0793718849902124,0.069319529290499,0.117905864043523,0.171518376646403,0.267015755793682,0.387644024190245,0.504921558482495,0.680837783227482,1.48670160625672,0.587015694438972,0.354136222986791,0.241884866544398,0.144712043651575,0.0860733531988378,0.0860733531988378,0.00230362011004154,0.00900539509221737,0.0793718849902124,0.0659686417994109,0.0609424639495542,0.0508901082498404,0.0575915764584659,0.0492148178910715,0.0592671735907852,0.0508901082498404,0.0492148178910715,0.0391624621913583,0.0458639303999837]

    angle_rods=[-69.7085049435832,-65.102438957013,-60.7387985579944,-56.2539554536555,-50.1933561186865,-43.691083139345,-40.3751702651225,-36.0115298661039,-28.9812281809283,-25.102438957013,-22.7994059637279,-20.1327446775708,-17.872860967341,-14.4357736354737,-11.6478894670853,-8.73880259337661,-7.0418436574262,-4.73881066414108,-2.79940596372786,-1.4487261532909,-0.496372970442728,0.836957672635784,1.07938326018743,2.1702883157143,3.86724725166471,3.98847013389612,5.2785465739819,8.71573882578662,10.0490694688651,11.7460485817267,13.5642303999085,13.9278586927804,18.4127017971193,18.490735042474,20.8369576726358,22.6551394908176,25.443023659206,32.3521024621502,40.2309037922122,47.2611853004767,51.9884741692784,57.3217967415924,60.8369374957246,65.6854492467577,71.8672512870469,78.8975731491337]
    rods = [0.322145356514886,0.62254323222309,0.734962087024005,0.799464753892758,0.804993580204956,0.932155818451623,1.05931805669829,1.12197778146298,1.1827945641236,1.24729723099235,1.34128666475261,1.47029192179673,1.53295156986803,1.51083641800601,1.41316102334424,1.19569500546528,1.06484688301049,0.817894021546642,0.570941160082797,0.412449059453787,0.0125329236731287,0.0070039439741561,0.412449059453787,0.565412333770599,0.639129711159682,0.764449007302283,0.987443774800047,1.23439663626389,1.37261652713495,1.42790448348338,1.352344317377,0.0106898281822876,0.0125329236731287,1.4205327917605,1.59192541042459,1.61404063897999,1.51820810972889,1.43159036769151,1.34865843316887,1.21781031071407,1.09617674539283,1.04273173114847,0.952428028209571,0.884239630519461,0.819736963650708,0.758920180990085]

    #plt.rc('text', usetex=True)
    plotcolors = ['#CC6677', '#332288', '#DDCC77', '#117733', '#88CCEE', '#882255', '#44AA99', '#999933', '#AA4499'] # tol

    plt.figure(figsize=(10/2.54, 8/2.54))
    plt.plot(angle, receptors, color="black",label='Cones')
    plt.plot(angle_rods, rods, color="gray",linestyle='--',label='Rods')
    plt.axvline(x=-2, color=plotcolors[0], linestyle=':', label='$\\pm$ 2°', alpha=0.5)
    plt.axvline(x=2, color=plotcolors[0], linestyle=':', alpha=0.5)
    plt.axvline(x=-10, color=plotcolors[1], linestyle=':', label='$\\pm$ 10°', alpha=0.5)
    plt.axvline(x=10, color=plotcolors[1], linestyle=':', alpha=0.5)
    #plt.title("t")
    plt.xlabel('Relative angle to fovea in degrees')
    plt.ylabel("Receptors per $\\text{mm}^2 \\times 10^5$")
    plt.xticks(rotation=45)
    #plt.xticks([wavelength[0], wavelength[-1]], rotation=45)
    #plt.yticks([cmf[i][0], cmf[i][-1]])
    #if i >= 7:
    #    plt.fill_between(wavelength, cmf[i], color='blue', alpha=0.3) 
    plt.ylim(0, 1.8)
    plt.xlim(-30, 30)
    #plt.grid()
    plt.legend()
    plt.tight_layout()
    plt.show() 

def plot_macadams_ellipsoids():
    """
    Plot the MacAdams ellipsoids in the xy-chromaticity diagram.

    References:
        - Günter Wyszecki and Walter Stanley Stiles, Color Science: Concepts and Methods, Quantitative Data and Formula (2nd edition), Wiley-Interscience. (July 28, 2000). ISBN 0-471-39918-3, Table 2(5.4.1)
        - CVRL, “New CIE XYZ functions transformed from the CIE (2006) LMS functions.” 2026. Accessed: Aug. 04, 2026. [Online]. Available: http://www.cvrl.org/ciexyzpr.htm
    """
    global xbar_1nm
    global ybar_1nm
    global zbar_1nm

    # create locus and bg area
    x_chroma, y_chroma, z_chroma, Y_chroma = calc_chroma(xbar_1nm, ybar_1nm, zbar_1nm)
    XYZ_spectral = np.vstack((x_chroma, y_chroma, z_chroma)).T
    xy_spectral = XYZ_spectral[:, :2] / XYZ_spectral.sum(axis=1, keepdims=True)

    # RGB stuff
    rgb_space = np.array([
        [255, 0, 0],    # Red
        [0, 255, 0],    # Green
        [0, 0, 255],    # Blue
    ])
    rgb_space_values = np.array([XYZ_to_xyY(sRGB_to_XYZ(rgb2))[:2] for rgb2 in rgb_space])

    # Create a grid of points within the bounding box of the polygon
    x_min, y_min = xy_spectral.min(axis=0)
    x_max, y_max = xy_spectral.max(axis=0)
    x, y = np.meshgrid(np.linspace(x_min, x_max, 180), np.linspace(y_min, y_max, 180))
    points = np.vstack((x.ravel(), y.ravel())).T

    # Determine which points are inside the polygon
    path = Path(xy_spectral)
    mask = path.contains_points(points)
    inside_points = points[mask]

    # Generate colors for each point based on coordinates
    illuminant = "D65"
    locus_colors = np.array([np.clip(XYZ_to_sRGB(xyY_to_XYZ(np.append(xy_val,xy_val[1])), illuminant), a_min = 0, a_max = 255) for xy_val in inside_points])
    # Data: columns x, y, 1e3*a, 1e3*b, t (deg)
    data = np.array([
        [0.160, 0.057, 0.85, 0.35, 62.5],
        [0.187, 0.118, 2.20, 0.55, 77.0],
        [0.253, 0.125, 2.50, 0.50, 55.5],
        [0.150, 0.680, 9.60, 2.30,105.0],
        [0.131, 0.521, 4.70, 2.00,112.5],
        [0.212, 0.550, 5.80, 2.30,100.0],
        [0.258, 0.450, 5.00, 2.00, 92.0],
        [0.152, 0.365, 3.80, 1.90,110.0],
        [0.280, 0.385, 4.00, 1.50, 75.5],
        [0.380, 0.498, 4.40, 1.20, 70.0],
        [0.160, 0.200, 2.10, 0.95,104.0],
        [0.228, 0.250, 3.10, 0.90, 72.0],
        [0.305, 0.323, 2.30, 0.90, 58.0],
        [0.385, 0.393, 3.80, 1.60, 65.5],
        [0.472, 0.399, 3.20, 1.40, 51.0],
        [0.527, 0.350, 2.60, 1.30, 20.0],
        [0.475, 0.300, 2.90, 1.10, 28.5],
        [0.510, 0.236, 2.40, 1.20, 29.5],
        [0.596, 0.283, 2.60, 1.30, 13.0],
        [0.344, 0.284, 2.30, 0.90, 60.0],
        [0.390, 0.237, 2.50, 1.00, 47.0],
        [0.441, 0.198, 2.80, 0.95, 34.5],
        [0.278, 0.223, 2.40, 0.55, 57.5],
        [0.300, 0.163, 2.90, 0.60, 54.0],
        [0.365, 0.153, 3.60, 0.95, 40.0],
    ])

    x = data[:,0]
    y = data[:,1]
    a = data[:,2] * 1e-2  # for 10x
    b = data[:,3] * 1e-2
    t_deg = data[:,4]
    t = np.deg2rad(t_deg)  # radians

    f = np.linspace(0, 2*np.pi, 180)

    plt.figure(figsize=(12.355/2.54,14/2.54))
    ax = plt.gca()

    plt.grid(True,alpha=0.5,zorder=1)
    #ax.scatter(inside_points[:, 0], inside_points[:, 1], color=locus_colors / 255.0, marker='h', s=8,zorder=2, alpha=0.05)
    #ax.scatter(xy_values[:, 0], xy_values[:, 1], color=rgb_clipped / 255.0,edgecolor='k', label='Measured Color',zorder=2)
    ax.fill(*xy_spectral.T, edgecolor='k', linewidth=2, fill=False,zorder=3)
    ax.fill(*rgb_space_values.T, label="sRGB Gamut", edgecolor='k', linewidth=1, fill=False,zorder=3)

    # Plot each ellipse
    for xi, yi, ai, bi, ti in zip(x, y, a, b, t):
        aa = ai * np.cos(f)
        bb = bi * np.sin(f)
        xx = xi + aa * np.cos(ti) - bb * np.sin(ti)
        yy = yi + aa * np.sin(ti) + bb * np.cos(ti)
        ax.plot(xx, yy, color='black', linewidth=1)

    # Plot centers
    ax.scatter(x, y, color='k', s=8)
    #for i, (xi, yi) in enumerate(zip(x, y)):
    #    ax.text(xi, yi, str(i+1), fontsize=8, ha='left', va='bottom')

    ax.set_xlabel('x')
    ax.set_ylabel('y')
    ax.set_title('Ellipsoids in CIE 1931 Chromaticity Diagram')
    ax.set_aspect('equal', 'box')
    #ax.set_xlim(0, 0.75)
    #ax.set_ylim(0, 0.85)
    plt.xlim(0, 0.75)
    plt.ylim(0, 0.85)
    plt.legend()
    plt.tight_layout()
    plt.show()

    return None

def repeatability_scale(readings):
    """    
    Calculate the repeatability for the scale as absolute weight.

    Example:
        >>> repeatability_scale(b3)
    """
    a = np.asarray(readings, dtype=float)
    return print("n: ", a.size,	"; mean: ", float(a.mean()), "; std_sigma: ", float(a.std()))

def repeatability_spm(meas_path):
    """
    Calculate the repeatability of the spectrophotometer as the error in change of SD.

    Example:
        >>> repeatability_spm(meas_path="paintmixer/paintmixer_data/mcdm_shortterm.csv")
    """
    df_meas = pd.read_csv(meas_path)
    spectra = np.stack(df_meas.loc[:, "spectrum-400nm":"spectrum-700nm"].to_numpy(), axis=0)

    col_means = np.mean(spectra, axis=0)# shape: (n_wavelengths,)
    #col_stds  = np.std(spectra, axis=0) 

    residuals = spectra - col_means

    res_flat = residuals[~np.isnan(residuals)].ravel()
    mean_of_residuals = res_flat.mean() # should be ~0 (numerical)
    std_of_residuals  = res_flat.std(ddof=0) # sample std across all residuals

    print("----------SPM----------")
    print("mean of residuals:",mean_of_residuals)
    print("Std.", std_of_residuals)

def mix_KS_to_SD(concentration_list: List[float], KS_dict_in: Dict[str, Dict[str, np.ndarray]], illuminant: str) -> np.ndarray:
    """
    Combine the K, S, K1 and K2 values for different colorants according to their concentrations.

    Args:
        concentration_list (List[float]): List of concentrations for each colorant.
        KS_dict_in (Dict[str, Dict[str, np.ndarray]]): Dictionary containing K and S values for colorants.
        illuminant (str): The scene illuminant.

    Returns:
        np.ndarray: sRGB value of the mixture.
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
        """
        Combine the K and S values for different colorants.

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

    K_inst = 1 # SPIN TEMP VAR

    return KS_to_SD(K_combined, S_combined, K1_combined, K2_combined, K_inst)

def spectral_error_by_scale_error(df_meas: dict, KS_dict, mixture_weights_in_gram, noise_error_in_gram, white_name):
    """
    Convert the absolute scale error into relative difference in SD for comparison with spm error and model fit by providing the mixture concentrations. This is specifically for the patches used to create the KS_dict. If the patch is just the masstone, there is ofc no error possible, so it shows up as zero.

    Args:
        df_meas (dict): dataframe of measurements the relative error is to be found.
        KS_dict (dict): The colorant database used for the measurement patches.
        mixture_weights_in_gram (float): In grams, gives how much paint is used for a paint patch.
        noise_error_in_gram (float): The absolute weighging error of the scale used for the patch creation.
        white_name (str): The column header for the white pigment used as tint.

    Example:
        >>>	spectral_error_by_scale_error(pd.read_csv("paintmixer/paintmixer_data/Winsor_and_Newton_Professional_Acrylics.csv") , KS_dict, 0.4, 0.00075, "Titanium_White")
    """

    pos = df_meas.columns.get_loc(white_name)
    cols_after = df_meas.columns[pos:]
    sub = df_meas[cols_after].fillna(0).astype(float)
    #row_lists = (sub / 100 * mixture_weights_in_gram).values.tolist()

    scaled = sub / 100.0 * mixture_weights_in_gram
    arr = scaled.values  # shape (n_rows, n_cols)

    # boolean mask where values are nonzero
    mask = arr != 0.0
    n_rows, n_cols = arr.shape
    n_iter = 500 # make higher for better result

    # prepare storage: list per row of length n_iter, each entry is a list of length n_cols
    row_mc_lists = [[] for _ in range(n_rows)]
    np.random.seed(42) # for reprod.
    for k in range(n_iter):
        noise = np.random.normal(loc=0.0, scale=noise_error_in_gram, size=arr.shape)
        noisy = arr.copy()
        # apply noise only where mask is True
        noisy[mask] = noisy[mask] + noise[mask]
        for i in range(arr.shape[0]):
            row_mc_lists[i].append(np.clip((noisy[i]/ noisy[i].sum()).tolist(),0,None))#normalize list

    illuminant = "D65"
    residual_all = []
    DE00_all = []
    for i in range(len(row_mc_lists)):
        residual = []
        DE00_inner = []
        for k in range(len(row_mc_lists[i])):
            noisy_SD = mix_KS_to_SD(row_mc_lists[i][k], KS_dict, illuminant)
            #s_RGB_noisy = XYZ_to_sRGB(ChromAdapt_XYZ(SD_to_XYZ(noisy_SD, illuminant), illuminant, "D65"), "D65")
            nonoise = mix_KS_to_SD((arr[i]/ arr[i].sum()), KS_dict, illuminant)
            #s_RGB_nonoise = XYZ_to_sRGB(ChromAdapt_XYZ(SD_to_XYZ(nonoise, illuminant), illuminant, "D65"), "D65")
            Lab_1 = XYZ_to_Lab(SD_to_XYZ(noisy_SD, illuminant), illuminant)
            Lab_2 = XYZ_to_Lab(SD_to_XYZ(nonoise, illuminant), illuminant)
            DE00_val = delta_e_2000(Lab_1, Lab_2)			
            #DE00_val = delta_e_2000_sRGB(mix(s_RGB_nonoise, KS_dict, illuminant), mix(s_RGB_noisy, KS_dict, illuminant), illuminant)
            res = noisy_SD - nonoise #meas
            residual.append(res)
            DE00_inner.append(DE00_val)
            DE00_all.append(DE00_val)

        residual_all.append(residual)
        DE00_inner = np.array(DE00_inner)
        print(f"For row{i} the std. is {np.std(residual)} and mean color difference is {np.mean(DE00_inner[np.isfinite(DE00_inner)])}.")
        #print(f"\tDE00_inner: {DE00_inner[np.isfinite(DE00_inner)]}.")

    DE00_all = np.ravel(np.array(DE00_all))
    residual_all = np.ravel(np.array(residual_all))
    MCDM = np.sum(DE00_all[np.isfinite(DE00_all)])/len(DE00_all[np.isfinite(DE00_all)])
    print("----------SCALE----------")
    print(f"mean spectral residual is {np.mean(residual_all)}")
    print(f"Std. of spectral residual is {np.std(residual_all)}")
    #print(f"MCDM: {MCDM}") #== np.mean(DE00_all[0])
    print(f"DE00_all: {np.mean(DE00_all)} pm {np.std(DE00_all)}")
    #print("Median cdm:", np.median(DE00_all[np.isfinite(DE00_all)]))

    return None

def algorithm_performance_comparison(KS_dict: Dict, save_figure: bool=False, **kwargs):
    """Compare the performance of the different methods in terms of wall time, NFE and solution quality. 

    Args:
        **kwargs: Additional keyword arguments.
            BFGS_filtered (bool, optional): Run the L-BFGS-B method in pre-filtered mode. (experimental)
            target_hex_list (List[str], optional): Run comparison with other targets (experimental)

    Examples:
        >>> algorithm_performance_comparison(KS_dict=KS_dict, save_figure=True)

    References:
        - Tol, P. 2021. “Colour Schemes.” Technical note SRON/EPS/TN/09-002 3.2. SRON. Available: https://sronpersonalpages.nl/~pault/data/colourschemes.pdf.
    """
    def get_sliced_inputs(full_dict, length):
        # dict items to list, slice it, and convert back to dict
        return dict(list(full_dict.items())[:length])
    
    """# used this to generate KS_dict
    KS_dict1 = load_KS_dict(dict_path='Winsor_and_Newton_Professional_Acrylics_KS_dict.pkl')
    KS_dict2 = load_KS_dict(dict_path='Winsor_and_Newton_Artists_Oils_KS_dict.pkl')
    # Concatenate into a new dictionary
    KS_dict = KS_dict1 | KS_dict2
    """
    lengths_to_test = [5, 8, 10, 14, 18]#, 10, 14, 18]#, 9, 10, 12, 15, 18]#, 12, 18]#, 12, 18]
    methods_defa = ["JAX"]#["L-BFGS-B", "L-BFGS-B+JAC", "JAX", "PSO"]#["L-BFGS-B", "L-BFGS-B+JAC", "JAX", "PSO"]#, "SADE"
    master_metrics = []
    
    methods = kwargs.get('methods', ["JAX"])

    for method in methods:
        for length in lengths_to_test:
            if (method == "L-BFGS-B+JAC") or (method == "JAX"):
                arg_variations = [["#c3bdc2"], ["#c3bdc2"], ["#c3bdc2"], ['#0f0b0c', '#252d2d', '#47423a', '#784d3b', '#687b74', '#878477', '#a88b6f', '#aab5b0', '#d8c4aa', '#ecede7']] # add warm up iterations
            else:
                arg_variations = [['#0f0b0c', '#252d2d', '#47423a', '#784d3b', '#687b74', '#878477', '#a88b6f', '#aab5b0', '#d8c4aa', '#ecede7']]# coco2017valtop10
            run_times = []
            arg_variations = kwargs.get('target_hex_list', arg_variations)
            BFGS_filtered_kwargs = kwargs.get("BFGS_filtered", False)
            for run_idx, current_arg in enumerate(arg_variations):
                t_start = time.perf_counter()
            
                sliced_params = get_sliced_inputs(KS_dict, length)
                reference_name = "Name_Painting_mountain"
                #target_hex_list_mountain = ["#8594b1","#909db7","#93a4b3","#a2a4b8","#a4b1b4","#b1afb9","#b3bcb9","#c3bdc2","#bbc7b8"]
                #pixel_count_list_mountain = [379569,511409,396399,384115,424510,313674,684127,290401,642180]
                #target_hex_list_default = ['#0f0b0c', '#252d2d', '#47423a', '#784d3b', '#687b74', '#878477', '#a88b6f', '#aab5b0', '#d8c4aa', '#ecede7']# coco2017valtop10
                pixel_count_list = [2000000] * len(current_arg)
                
                df_results, results_txt, metrics = calc_results_unmix(target_hex_list=current_arg, #required
                                                            KS_dict=sliced_params, #required
                                                            pixel_count_list=pixel_count_list, 
                                                            illuminant="D50",
                                                            reference_name=reference_name,  
                                                            material="Acrylic",
                                                            total_pixels=4724*3543, 
                                                            canvas_size_cm2=30*40,
                                                            DE00_tolerance=0.01,
                                                            calc_method=method, #minset_MI_var
                                                            scale_error_in_gram=0.00075, # eval process variablility
                                                            var_weight = 1,
                                                            cii_weight = 0,	
                                                            mi_weight = 0,
                                                            K_inst = 1, # SPIN = 1, SPEX = 0
                                                            algorithm_performance_metrics=True,
                                                            BFGS_filtered = BFGS_filtered_kwargs)

                t_end = time.perf_counter()
                run_times.append(t_end - t_start)
                is_last_run = run_idx == (len(arg_variations) - 1)
                if is_last_run: 
                    master_metrics.append(metrics)
            
            if (method == "L-BFGS-B+JAC") or (method == "JAX"):
                diffs = np.diff(run_times[:-1]) # last is actual benchmark
                progress_str = " -> ".join([f"{d:+.4f}s" for d in diffs])
                print(f"{method} (Length {length}) warm-up time diffs: {progress_str}")  

    algo_data = {}
    for method in methods:
        algo_data[method] = np.array([run["mean_wall_time_elapsed"] for run in master_metrics if run["algorithm"] == method])

    fig, ax = plt.subplots(figsize=(8/2.54, 8/2.54))
    plotcolors = ['#CC6677', '#332288', '#DDCC77', '#117733', '#88CCEE', '#882255', '#44AA99', '#999933', '#AA4499']
    markers = ['s', 'o', '^', 'h', 'P']
    for (name, times), marker, plotcolor in zip(algo_data.items(), markers, plotcolors):
        ax.plot(lengths_to_test, times, color=plotcolor, marker=marker, linestyle='-', linewidth=2, label=name)

    ax.set_xlabel('Dimensions [$n$]')
    ax.set_ylabel('$t_{\\text{wall-clock}}$ [$s$]')
    ax.grid(True)
    ax.legend()
    plt.tight_layout()
    if save_figure == True:
        full_path = os.path.join(os.path.dirname(os.path.realpath(__file__)), f"crossover.pdf")
        plt.savefig(full_path, bbox_inches='tight', pad_inches=0.05, transparent=True)
        df = pd.DataFrame(master_metrics)

        def format_smart_decimals(val):
            # If float could be int, make it int
            if val.is_integer():
                return f"{int(val)}"
            else:
                return f"{val:.3f}"

        # 'KS_dict length (n)', 'algorithm' are preserved as identifiers, but value_vars are "melted" to "Metric"
        df_melted = df.melt(
            id_vars=['KS_dict_len', 'algorithm'],
            value_vars=['mean_len_suitable_combinations_dict',"mean_loss", 'mean_of_mean_pv_mu', 'mean_of_mean_pv_std', 'pct_between_var', 'mean_nfev', 'mean_wall_time_elapsed', "mean_colorant_count", "time_hull_construction"],
            var_name="Metric",
            value_name="Value"
        )

        final_df = df_melted.pivot(
            index=['KS_dict_len', "Metric"],
            columns='algorithm',
            values="Value"
        )

        latex_str = final_df.to_latex(multirow=True, column_format="|l|l|l|l|l|",float_format=format_smart_decimals)
        import re
        latex_str = re.sub(r'(?<!\\)_', r'\\_', latex_str) # so annoying
        print(latex_str)
    return master_metrics

def extract_global_median_cut_palette(folder_path, num_colors=10, pixels_per_image=5000):
    """Takes a path to a set of images and calculates the most representative colors with median cut algorithm.
    
    Returns:
        Tuple[List, List]: First return is a list sRGB colors and the second is a list of hex encoded colors.

    Examples:
        >>> subfolder_directory = "./images/val2017" # COCO dataset
        >>> _, top10_array = extract_global_median_cut_palette(subfolder_directory, num_colors=10)

    """
    if not HAS_GAMUT_PACKAGES: raise ImportError(ImportError_txt)  
    image_files = [
        f for f in os.listdir(folder_path) 
        if os.path.splitext(f)[1].lower() in ('.jpg', '.jpeg', '.png', '.tif', '.tiff')
    ]
    
    if not image_files:
        print(f"Error: No valid images found in '{folder_path}'")
        return None

    print(f"Analyzing {len(image_files)} images.")
    pooled_pixels = []
    rng = np.random.default_rng(seed=42)

    for idx, filename in enumerate(image_files):
        path = os.path.join(folder_path, filename)
        with Image.open(path) as img:
            img_rgb = img.convert('RGB')
            img_rgb.thumbnail((400, 400)) # downsample 
            img_array = np.array(img_rgb)
            flat_pixels = img_array.reshape(-1, 3)
            num_pixels = flat_pixels.shape[0]
            sample_size = min(pixels_per_image, num_pixels)
            sample_indices = rng.choice(num_pixels, size=sample_size, replace=False) # random pixel selection; no replacement bc we want unique samples
            sampled_flat = flat_pixels[sample_indices]
            pooled_pixels.append(sampled_flat)
            
        if (idx + 1) % 500 == 0: print(f"Sampled {idx + 1}/{len(image_files)} images...")# very elegant isnt it

    master_pixel_array = np.vstack(pooled_pixels) # (samples, 3)
    print(f"Number of pixels for quantization with Median Cut: {master_pixel_array.shape[0]}")

    # generate temporary image from pooled pixels with (1, (samples, 3))
    master_image = Image.fromarray(master_pixel_array.astype(np.uint8).reshape(1, -1, 3), 'RGB')
    quantized_master = master_image.quantize(colors=num_colors, method=Image.Quantize.MEDIANCUT) # median cut is also used for image processing with GIMP; its better than k-means clustering in my experience
    flat_palette = quantized_master.getpalette()
    global_palette = np.array(flat_palette[:num_colors * 3]).reshape(-1, 3) # (num_colors, 3)
    colormap = [f"#{rgb[0]:02x}{rgb[1]:02x}{rgb[2]:02x}" for rgb in global_palette[::-1]] # (num_colors, 1)
    print(f"Colormap: \n\t{colormap}")
    return global_palette, colormap

def calc_effective_coverage(KS_dict, subfolder_directory, n_targets: int = 100, DE00_tolerance: float = 0.01, K_inst: float = 1):
    """ Finds the coverage of a colorant dataset for a given set of images (For example the COCO2017val dataset.) 
    
    Examples:
        >>> subfolder_directory = "./images/val2017" # COCO dataset
        >>> coverage = calc_effective_coverage(KS_dict, subfolder_directory, n_targets = 10, DE00_tolerance = 0.01, K_inst=1)

    References:
        - T.-Y. Lin et al., “MS COCO 2017 Validation Image Dataset.” COCO Consortium, 2017. Accessed: Jul. 26, 2026. [Online]. Available: http://images.cocodataset.org/zips/val2017.zip
    """
    if os.path.exists(subfolder_directory):
        _, colormap = extract_global_median_cut_palette(subfolder_directory, num_colors=n_targets, pixels_per_image=5000)    
    else:
        print(f"Directory '{subfolder_directory}' not found.")
    
    df_results, results_txt = calc_results_unmix(target_hex_list=colormap, #required
                                                KS_dict=KS_dict, #required
                                                pixel_count_list=([2000000] * n_targets), 
                                                illuminant="D50",
                                                reference_name="Name_Painting_mountain",
                                                material="Acrylic",
                                                total_pixels=4724*3543, 
                                                canvas_size_cm2=30*40,
                                                DE00_tolerance=DE00_tolerance,
                                                calc_method="JAX", #minset_MI_var
                                                scale_error_in_gram=0.00075, # eval process variablility
                                                var_weight = 1,
                                                cii_weight = 0,	
                                                mi_weight = 0,
                                                K_inst = K_inst,)

    coverage = (df_results['deltaE00'] < DE00_tolerance).sum()/n_targets
    print(f"Effective dataset coverage (below limit): {coverage*100} pct.")
    return coverage

def plot_acrylic_analysis_chisq(file_paths, row_start=0, row_end=50, col_start=3, col_end=34, exclude_black=True, ks_dict_path="./Winsor_and_Newton_Professional_Acrylics_KS_dict.pkl", illuminant='D65', scale_noise=0.00465, n_meas=1519, n_params=512, save_pdf=None, black_name='Ivory_Black', white_name="Titanium_White"):
    """Calc SD and residuals from the repeat measurements, look at heteroscedastic relationship and use linear model to improve the accuracy of the SD contribution of the SPM to the reduced chi-squared score. Input files need exactly the right structure for this to work.
    
    Examples:
        >>> plot_acrylic_analysis_chisq(file_paths=[
                                    './Winsor_and_Newton_Professional_Acrylics.csv',
                                    './Winsor_and_Newton_Professional_Acrylics_run3.csv',
                                    './Winsor_and_Newton_Professional_Acrylics_run4.csv',
                                    './Winsor_and_Newton_Professional_Acrylics_run5.csv',
                                    './Winsor_and_Newton_Professional_Acrylics_run6.csv',
                                ],
                                ks_dict_path="./Winsor_and_Newton_Professional_Acrylics_KS_dict.pkl",
                                save_pdf='sample_plot_hetero.pdf'
                                )

    """
    def _visualize():
        # share norm between fitted SD and measured SD for comparison
        std_vmin = min(raw_std_grid.min(), fitted_std_grid.min())
        std_vmax = max(raw_std_grid.max(), fitted_std_grid.max())
        shared_norm = plt.Normalize(vmin=std_vmin, vmax=std_vmax)

        # Figure 1: measurement data
        fig, axes = plt.subplots(1, 3, figsize=(12, 4))

        # mean spectral reflecances
        im0 = axes[0].imshow(mean_grid, cmap="viridis", origin="upper")
        axes[0].set_title(f"SPM Measurement Mean (n={n_trials})")
        cbar0 = fig.colorbar(im0, ax=axes[0], shrink=0.8)
        cbar0.set_label('Reflectance Ratio')

        # std dev from the trials per cell
        im1 = axes[1].imshow(raw_std_grid, cmap="magma", norm=shared_norm, origin="upper")
        axes[1].set_title(f"SPM Measurement SD (n={n_trials})")
        cbar1 = fig.colorbar(im1, ax=axes[1], shrink=0.8)
        cbar1.set_label('SD')

        """
        # residuals between mean of trials and the model (only based on one trial though)
        residuals = mean_grid - model_grid
        max_abs = np.max(np.abs(residuals))
        im3 = axes[2].imshow(residuals, cmap="coolwarm", norm=plt.Normalize(vmin=-max_abs, vmax=max_abs), origin="upper")
        axes[2].set_title("Residuals (Mean - Model)")
        cbar3 = fig.colorbar(im3, ax=axes[2], shrink=0.8)
        cbar3.set_label('Residual Error')
        """
        mu_curve = np.linspace(means_flat.min(), means_flat.max(), 200)
        axes[2].scatter(means_flat, raw_stds_flat, s=10, alpha=0.6, color='gray', label=f'Cell SD (n={n_trials})')
        axes[2].plot(mu_curve, sigma_model(mu_curve, *popt), 'r-', lw=2, label=model_str)
        axes[2].set_xlabel("Cell Mean")
        axes[2].set_ylabel("Cell SD")
        axes[2].set_title("Heteroscedastic Relationship")
        axes[2].legend(fontsize=8)
        axes[2].grid(True, alpha=0.3)

        # labels for better overview
        for ax in [axes[0], axes[1]]:
            ax.set_xlabel("Wavelength")
            ax.set_ylabel("Dataset Rows")
            ax.set_yticks([0, 7, 13, 19, 25, 31, 37])
            ax.set_yticklabels(["IB\n&TW", "CRL", "CYM", "UB", "DP", "PBG", "PGB"])
            ax.set_xticks([0, 10, 20, 30])
            ax.set_xticklabels(["400nm", "500nm", "600nm", "700nm"], ha="center")

        plt.tight_layout()
        if save_pdf: plt.savefig(save_pdf, format='pdf')
        plt.show()

        # Figure 2: fitted data
        fig2, axes2 = plt.subplots(1, 3, figsize=(12, 4))

        # show relationship between mean and sd
        ax_scatter = axes2[0]
        ax_scatter.scatter(means_flat, raw_stds_flat, s=10, alpha=0.6, color='gray', label=f'Cell SD (n={n_trials})')
        mu_curve = np.linspace(means_flat.min(), means_flat.max(), 200)
        ax_scatter.plot(mu_curve, sigma_model(mu_curve, *popt), 'r-', lw=2, label=model_str)
        ax_scatter.set_xlabel("Cell Mean")
        ax_scatter.set_ylabel("Cell SD")
        ax_scatter.set_title("Heteroscedastic Relationship")
        ax_scatter.legend(fontsize=8)
        ax_scatter.grid(True, alpha=0.3)

        # SD fit to heteroscedastic relationship
        im2 = axes2[1].imshow(fitted_std_grid, cmap="magma", norm=shared_norm, origin="upper")# reuse the range from Fig. 1 to compare 
        axes2[1].set_title(f"Fitted SD (linear model)")
        cbar2 = fig2.colorbar(im2, ax=axes2[1], shrink=0.8)
        cbar2.set_label('Model SD')
        ax_fit = axes2[1]
        ax_fit.set_xlabel("Wavelength")
        ax_fit.set_ylabel("Dataset Rows")
        ax_fit.set_yticks([0, 7, 13, 19, 25, 31, 37])
        ax_fit.set_yticklabels(["IB\n&TW", "CRL", "CYM", "UB", "DP", "PBG", "PGB"])
        ax_fit.set_xticks([0, 10, 20, 30])
        ax_fit.set_xticklabels(["400nm", "500nm", "600nm", "700nm"], ha="center")

        # if we look at the bins, the model is always too high of values; kind of biased to the top
        bin_residuals = bin_mean_grid - bin_model_grid
        max_abs = np.max(np.abs(bin_residuals))
        im2 = axes2[2].imshow(bin_residuals, cmap="coolwarm", norm=plt.Normalize(vmin=-max_abs, vmax=max_abs), origin="upper")
        axes2[2].set_title("Residuals (Mean - Model)")
        cbar3 = fig2.colorbar(im2, ax=axes2[2], shrink=0.8)
        cbar3.set_label('Residual Error')

        ax_bin = axes2[2]
        ax_bin.set_xlabel("Wavelength")
        ax_bin.set_ylabel("Dataset Rows")
        ax_bin.set_yticks([0, 7, 13, 19, 25, 31, 37])
        ax_bin.set_yticklabels(["IB\n&TW", "CRL", "CYM", "UB", "DP", "PBG", "PGB"])
        ax_bin.set_xticks([0, 10, 20, 30])
        ax_bin.set_xticklabels(["400nm", "500nm", "600nm", "700nm"], ha="center")

        plt.tight_layout()
        if save_pdf: plt.savefig(save_pdf.replace('.pdf', '_scatter.pdf'), format='pdf')
        plt.show()

        """
        # residuals between mean of trials and the model (only based on one trial though)
        residuals = mean_grid - model_grid
        max_abs = np.max(np.abs(residuals))
        im3 = axes[2].imshow(residuals, cmap="coolwarm", norm=plt.Normalize(vmin=-max_abs, vmax=max_abs), origin="upper")
        axes[2].set_title("Residuals (Mean - Model)")
        cbar3 = fig.colorbar(im3, ax=axes[2], shrink=0.8)
        cbar3.set_label('Residual Error')
        """
        residuals = mean_grid - model_grid
        max_abs   = np.max(np.abs(residuals))
        fig, ax = plt.subplots(figsize=(4,4))
        im = ax.imshow( residuals, cmap="coolwarm", norm=plt.Normalize(vmin=-max_abs, vmax=max_abs), origin="upper",)
        ax.set_title("Residuals (Mean − Model)")
        cbar = fig.colorbar(im, ax=ax, shrink=0.8)
        cbar.set_label("Residual Error")

        plt.tight_layout()
        if save_pdf: plt.savefig(save_pdf.replace('.pdf', '_residuals.pdf'), format='pdf')
        plt.show()

    # import the measurement data and form grids
    trials = []
    for f in file_paths:
        df_raw = pd.read_csv(f)
        if exclude_black:# the optimization actually does not use the black measurements by default
            df_raw = df_raw[df_raw['Ivory_Black'] != 1].reset_index(drop=True)
        grid = df_raw.iloc[row_start:row_end, col_start:col_end].values.astype(float)
        trials.append(grid)

    stacked_grid = np.stack(trials, axis=0) # (n_trials, n_rows, n_cols)
    mean_grid_orig = np.mean(stacked_grid, axis=0)  # (n_rows, n_cols)
    raw_std_grid_orig = np.std(stacked_grid, axis=0, ddof=1)
    n_trials = len(file_paths)
    n_cells = mean_grid_orig.size

    # fit SD to linear model
    means_flat = mean_grid_orig.ravel()
    raw_stds_flat = raw_std_grid_orig.ravel()

    def sigma_model(mu, a, b):
        return np.clip(a + b * mu, 1e-8, None)

    p0 = [raw_std_grid_orig.mean(), 0.0]
    popt, pcov = curve_fit(sigma_model, means_flat, raw_stds_flat, p0=p0, bounds=([0, 0], [np.inf, np.inf]))
    model_str = f"SD = {popt[0]:.6f} + {popt[1]:.6f}$\\mu$"
    
    # fitted value grid
    fitted_std_flat = sigma_model(means_flat, *popt)
    fitted_std_grid = fitted_std_flat.reshape(mean_grid_orig.shape)

    """
    # T-test to see if a relationship is there (t=34 is strong evidence)
    # SOURCE? https://en.wikipedia.org/wiki/Student%27s_t-test
    if popt[1] > 0: # proportional term from SD to mu
        stderr_beta = np.sqrt(pcov[1, 1]) if pcov is not None else 0 # standard error of the regression is element 1,1 in the covariance matrix, as the variance of the beta parameter (this is different from SE of the mean which is SD/sqrt(n))
        t_stat = popt[1] / stderr_beta if stderr_beta > 0 else 0 # because we do null hypothesis testing, the reference value is 0 and not present
        print(f"T-test: b={popt[1]:.6f} pm {stderr_beta:.6f}, t={t_stat:.2f}")
    """
    
    # create grid of model predictions
    KS_dict = load_KS_dict(dict_path=ks_dict_path)
    df_meas = pd.read_csv(file_paths[0])
    if exclude_black:
        df_meas = df_meas[df_meas[black_name] != 1].reset_index(drop=True)
    df_meas.fillna(0, inplace=True)

    sd_mixed = []
    for i in range(len(df_meas)):
        concentrations = (df_meas.iloc[i][white_name:].to_numpy() / 100).astype(float)
        sd_mixed.append(mix_KS_to_SD(concentrations, KS_dict, illuminant))

    # the visual should be flipped to be in line with the intial patch layout
    mean_grid  = np.flip(mean_grid_orig, axis=0)
    raw_std_grid = np.flip(raw_std_grid_orig, axis=0)
    fitted_std_grid = np.flip(fitted_std_grid, axis=0)
    model_grid = np.flip(np.array(sd_mixed), axis=0)

    # bin into colors, just as the optimization does to see bias in the pigment characterization
    starts = [0] + list(range(7, 43, 6))
    ends = starts[1:] + [len(model_grid)]
    slices = list(zip(starts, ends))
    bin_model_grid = np.array([model_grid[s:e, :].mean(axis=0) for s, e in slices])
    bin_mean_grid = np.array([mean_grid[s:e, :].mean(axis=0) for s, e in slices])
    bin_lengths = [e - s for s, e in slices]
    bin_model_grid = np.repeat(bin_model_grid, bin_lengths, axis=0)
    bin_mean_grid = np.repeat(bin_mean_grid, bin_lengths, axis=0)

    _visualize()

    # chi-squared metrics
    combined_std = np.sqrt(scale_noise**2 + fitted_std_grid**2)
    chi_sq = np.sum(((mean_grid - model_grid) / combined_std) ** 2)

    combined_std_raw = np.sqrt(scale_noise**2 + raw_std_grid**2)
    chi_sq_raw = np.sum(((mean_grid - model_grid) / combined_std_raw) ** 2)

    dof = n_meas - n_params

    print(f"Mean raw SPM SD:\t\t{np.sqrt(np.mean(raw_std_grid**2)):.6f}")
    print(f"Raw Reduced Chi-Squared:\t{chi_sq_raw / dof:.4f}")
    print(f"Mean fitted SPM SD:\t\t{np.sqrt(np.mean(fitted_std_grid**2)):.6f}")
    print(f"Fitted Reduced Chi-Squared:\t{chi_sq / dof:.4f}")

def system_comparison():
    """
    Compare the systems: is our system significantly different in performance compared to the others (ideally better)?
    We use Friedman test and Wilcoxon as post-hoc pairwise comparison method. (We did not correct for multiple testing type 1 error, because the results are significant enough for it to not make an impact.)


    References:
        https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.friedmanchisquare.html
        https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.wilcoxon.html#scipy.stats.wilcoxon
    """
    hex_list=['#0f0b0c', '#252d2d', '#47423a', '#784d3b', '#687b74', '#878477', '#a88b6f', '#aab5b0', '#d8c4aa', '#ecede7'] # the coco2017val top 10 targets 
    data_pm = dataset_comparison_toHEX_verification(meas_path="paintmixer/paintmixer_data/acrylic_eval_compare_patches_coco_CB.csv", hex_list=hex_list, illuminant="D50")
    data_sl = dataset_comparison_toHEX_verification(meas_path="paintmixer/paintmixer_data/acrylic_eval_compare_patches_coco_260820_sl.csv", hex_list=hex_list, illuminant="D50")
    data_tc = dataset_comparison_toHEX_verification(meas_path="paintmixer/paintmixer_data/acrylic_eval_compare_patches_coco_260820_tc.csv", hex_list=hex_list, illuminant="D50")

    df = pd.DataFrame({'PaintMixer': data_pm, 'SensualLogic': data_sl, 'TryColors': data_tc})

    # We rank the systems per block(row) across the three systems(treatments) 
    target_ranks = df.rank(axis=1, ascending=True)
    mean_ranks = target_ranks.mean(axis=0)

    print("\nMean rank of each system:")
    for sys_name, rank in mean_ranks.items():
        print(f"\t{sys_name}: {rank:.2f}")

    # The Friedman test (here called friedmanchisquare) checks if our sampling techniques(k; the three systems) show some consistant ranking difference across the blocks (n; targets), aka checks null hypothesis. Technically, this function should not be used for n<=10 and k<6, according to the scipy documentation, but the p-value is very small, so I chose to ignore it. See scipy documentation for more details.
    stat, p_value = stats.friedmanchisquare(df['PaintMixer'], df['SensualLogic'], df['TryColors'])
    print("Friedman test:")
    print(f"\tFriedman Chi^2: {stat:.4f}")
    print(f"\tp-value       : {p_value:.4f}")

    # post-hoc analysis is required to check how the systems actually rank, not just that there is some significant difference between them.
    limitval = 0.01 # This is a very low threshold, and it should hold. Means we are like 99pct sure that this is the case.
    if p_value < limitval:
        pairs = [('PaintMixer', 'SensualLogic'), ('PaintMixer', 'TryColors')]
        raw_p_values = []
        pair_labels = []

        for sys1, sys2 in pairs:
            res = stats.wilcoxon(df[sys1], df[sys2], zero_method='wilcox') # This tests if the difference between two systems is about zero, if not, then that shows one performs significantly differently than the other.
            raw_p_values.append(res.pvalue) # append p-value for that pairing
            pair_labels.append(f"{sys1} and {sys2}")

        # because we only want to check if our system is significantly different from the others, we only need two comparisons, and because the p-values are very low, we dont need multiplicity correction to see that they are sufficiently different. Type 1 errors can not close the gap to the limitval value we selected.
        print("Post-hoc analysis:")
        for label, raw_p in zip(pair_labels, raw_p_values):
            print(f"\t{label:30s} | Wilcoxon p: {raw_p:.4f} | Significant: {True if raw_p < limitval else False}")
    else:
        print(f"No significant difference found (p = {p_value:.4f} >= {limitval}).")
