"""
AI Tool Usage Disclaimer: In part, AI-based tools were used to assist during the implementation of this codebase for occasional debugging and questions related to basic syntax and usage of native and third-party functions. AI was used to create boilerplate docstrings from the type hints. All code has been reviewed, and tested line-by-line by the author. The author considers this usage as minor, similar to using search engines and package documentation.

This module contains functions relating to colorant characterization.

Examples:
    >>> from paintmixer.characterization import generate_KS_dict
    >>> from importlib import resources
    >>> data_resource = str(resources.files("paintmixer").joinpath("paintmixer_data/Winsor_and_Newton_Professional_Acrylics.csv"))
    >>> KS_dict = generate_KS_dict(meas_path=data_resource,
						   white_name="Titanium_White",
						   black_name="Ivory_Black", 
						   save_dict=False,
						   visualize=False)
"""

from paintmixer.utils import *
import os # for data import/export
import numpy as np # for everything
from typing import Any, List, Tuple, Dict, Union # for type hints
import pandas as pd # to access the measurements
import time # to measure calc time
from scipy.optimize import minimize # for optimiation
import pickle # for storage
import matplotlib.pyplot as plt # for visualization

def Rm2Ri(Rm: np.ndarray) -> np.ndarray:
	"""
	Applies Saunderson correction to convert reflectance measurement to internal reflectance.

	Args:
		Rm (np.ndarray): Measured reflectance spectrum.

	Returns:
		np.ndarray: Internal reflectance spectrum.

	References:
		- C. Oleari, Standard Colorimetry, Definitions, Algorithms and Software. John Wiley & Sons, Inc., 2016, isbn: 978-1-118-89444-6.
	"""
	# K1 and K2 presupposed, but not a huge problem since this is only used before the optimization
	K1 = 0.03 
	K2 = 0.5
	# Saunderson Correction from real measurement to internal reflectance
	R_i_infinity = (Rm - K1) / ((1 - K1) * (1 - K2) + K2 * Rm - K1 * K2)
	return R_i_infinity

def KS_bw(black: List[float], tint: List[float], white: List[float], c_tint: float) -> List[np.ndarray]:
	"""
	Calculate K and S from Rm for black and white colors.

	Args:
		black (List[float]): Reflectance values for the black component.
		tint (List[float]): Reflectance values for the tinted component.
		white (List[float]): Reflectance values for the white component.
		c_tint (float): Concentration of the tint component (range 0-1).

	Returns:
		List[np.ndarray]: [K_white, S_white, K_black, S_black]
	
	References:
		- C. Oleari, Standard Colorimetry, Definitions, Algorithms and Software. John Wiley & Sons, Inc., 2016, isbn: 978-1-118-89444-6.
	"""
	ck = c_tint
	cw = 1 - c_tint
	S_white = np.empty((len(white), 0))
	K_white = np.empty((len(white), 0))
	S_black = np.empty((len(black), 0))
	K_black = np.empty((len(black), 0))

	for i in range(len(black)):
		Mw = ((1-Rm2Ri(white[i]))**2)/(2 * Rm2Ri(white[i]))
		Mk = ((1-Rm2Ri(black[i]))**2)/(2 * Rm2Ri(black[i]))
		Mkw = ((1-Rm2Ri(tint[i]))**2)/(2 * Rm2Ri(tint[i]))
		
		S_white = np.append(S_white, 1)
		K_white = np.append(K_white, Mw)   
		K_black = np.append(K_black, (-1 * ((cw * (Mw - Mkw))/((1-cw)*(Mk - Mkw))) * Mk))
		S_black = np.append(S_black, (-1 * ((cw * (Mw - Mkw))/((1-cw)*(Mk - Mkw)))))

	return [K_white, S_white, K_black, S_black]

def KS_color(
	K_W: np.ndarray, S_W: np.ndarray, K_K: np.ndarray, S_K: np.ndarray, 
	m_CW: np.ndarray, m_CK: np.ndarray, c_CW: float, c_CK: float
) -> List[np.ndarray]:
	"""
	Calculate the combined K and S values for a color mixture based on Oleari's method.

	Args:
		K_W (np.ndarray): Absorption coefficients of the white component.
		S_W (np.ndarray): Scattering coefficients of the white component.
		K_K (np.ndarray): Absorption coefficients of the black component.
		S_K (np.ndarray): Scattering coefficients of the black component.
		m_CW (np.ndarray): Measurement data for the white component.
		m_CK (np.ndarray): Measurement data for the black component.
		c_CW (float): Concentration of the colorant in white mixture.
		c_CK (float): Concentration of the colorant in black mixture.

	Returns:
		List[np.ndarray]: The combined K and S values for the color mixture.

	References:
		- C. Oleari, Standard Colorimetry, Definitions, Algorithms and Software. John Wiley & Sons, Inc., 2016, isbn: 978-1-118-89444-6.
	"""

	S_Color = np.empty((len(m_CW), 0))
	K_Color = np.empty((len(m_CW), 0))

	for i in range(len(m_CK)):
		MCK = ((1-Rm2Ri(m_CK[i]))**2)/(2 * Rm2Ri(m_CK[i]))
		MCW = ((1-Rm2Ri(m_CW[i]))**2)/(2 * Rm2Ri(m_CW[i]))

		S_Color_calc = ((((1-c_CK)*(MCK* S_K[i] - K_K[i]))/(c_CK)) - (((1-c_CW)*(MCW* S_W[i] - K_W[i]))/(c_CW))) * ((1)/(MCW - MCK))
		K_Color_calc = ((((1-c_CK)*(MCK* S_K[i] - K_K[i]))/(c_CK * MCK)) - (((1-c_CW)*(MCW* S_W[i] - K_W[i]))/(c_CW * MCW))) * ((1)/((1/MCK) - (1/MCW)))

		S_Color = np.append(S_Color, S_Color_calc)
		K_Color = np.append(K_Color, K_Color_calc) 
	
	return[K_Color, S_Color]

def model_function(
	x: np.ndarray, colorant_concentration: float, K_White: np.ndarray, S_White: np.ndarray, K1_white: float=None, K2_white: float=None
) -> np.ndarray:
	"""
	Model function to calculate spectral distribution for a given colorant characteriation x.

	Args:
		x (np.ndarray): Initial guess containing K1, K2, K and S values.
		colorant_concentration (float): Concentration of the colorant.
		K_White (np.ndarray): Absorption coefficients for the white component.
		S_White (np.ndarray): Scattering coefficients for the white component.

	Returns:
		np.ndarray: Reflectance values based on Kubelka-Munk theory.
	"""
	K1, K2 = x[0], x[1]
	Ks = x[2:2 + 31]
	Ss = x[2 + 31:]

	c_W = 1 - colorant_concentration
	c_C = colorant_concentration
	# if we optimize K1 and K2 for white, then we can not combine it
	if K1_white != 0 and K2_white != 0:
		K1 = c_C * K1 + c_W * K1_white
		K2 = c_C * K2 + c_W * K2_white

	K_combined = (c_W * K_White) + (c_C * Ks)
	S_combined = (c_W * S_White) + (c_C * Ss) 
	K_inst = 1 # SPIN
	Ri_inf = 0 #np.empty((len(Ks), 0))
	Rm = np.empty((len(Ks), 0))

	for i in range(len(Ks)):
		# Handle division by zero (practical solution)
		if (S_combined[i]) != 0:
			KS = (K_combined[i]/S_combined[i])
			Ri_inf_1 = 1 + KS
			#Ri_inf_2 = ((K_combined[i]/S_combined[i])**2 + 2*(K_combined[i]/S_combined[i]))**(1/2)	
			Ri_inf_2 = np.sqrt((KS**2) + (2*KS))	
			Ri_inf = Ri_inf_1 - Ri_inf_2
		else:
			Ri_inf = 0.04 # eps

		Rm = np.append(Rm, K_inst * K1 + (((1-K1)*(1-K2)*Ri_inf)/(1-(K2*Ri_inf)))) # Saunderson Correction

	return Rm # =SD = spectral distribution

def objective_function(
	x: np.ndarray, measurements: List[np.ndarray], ladder_concentrations: List[float], 
	K_White: np.ndarray, S_White: np.ndarray, K1_white: float=None, K2_white: float=None, col: str=None, meas: List[np.ndarray]=None, white_name: str=None, black_name: str=None, includeCB: bool=False, o_KKKS_black: List[np.ndarray] = None
) -> float: #, meas: List[np.ndarray]=None #change for CB
	"""
	Objective function to minimize the difference between model estimates and measurements.
	We minimize the RMS error because it penalizes both variance and bias, 
	while standard deviation of the residuals does not take into account bias.

	Args:
		x (np.ndarray): Initial guess containing K1, K2, K and S values.
		measurements (List[np.ndarray]): Actual measurements to compare against.
		ladder_concentrations (List[float]): List of colorant concentrations.
		K_White (np.ndarray): Absorption coefficients for the white component.
		S_White (np.ndarray): Scattering coefficients for the white component.
		K1_white (bool): First Saunderson coefficient for the white tint.
		K2_white (bool): Second Saunderson coefficient for the white tint.
		col (str): Color, or rather paint, to be optimized.

	Returns:
		float: Total error (RMS) between the model estimates and actual measurements.
	"""
	total_error = []
	for i in range(len(measurements)):
		model_estimates = model_function(x, ladder_concentrations[i], K_White, S_White, K1_white, K2_white)
		error = model_estimates - measurements[i]
		total_error.append(error)

	#"""#change for CB
	if includeCB and (col != white_name and col != black_name):
		
		# these values are from the characterizations before colors; its just for experimentation
		K_sec = np.array(o_KKKS_black[2])
		S_sec = np.array(o_KKKS_black[3])
		K1_sec = o_KKKS_black[0]
		K2_sec = o_KKKS_black[1]
		model_estimates = model_function(x, 0.99, K_sec, S_sec, K1_sec, K2_sec)
		error = model_estimates - meas
		total_error.append(error)
	#"""
	
	R = np.concatenate(total_error) # all residuals pooled together
	rmse = np.sqrt(np.mean(R ** 2))
	return rmse

def optimized_KS(
	measurement_ladder: List[np.ndarray], concentration_ladder: List[float], 
	initial_K: np.ndarray, initial_S: np.ndarray, K_White: np.ndarray, S_White: np.ndarray, col: str, visualize: bool = True, K1_white: float=None, K2_white: float=None, white_name: str=None, black_name: str=None, df_meas: Dict=None, includeCB: bool=False, o_KKKS_black: List[np.ndarray] = None
) -> List[np.ndarray]:
	"""
	Optimize K and S values using the provided initial guesses and measurements.

	Args:
		measurement_ladder (List[np.ndarray]): List of measurement data.
		concentration_ladder (List[float]): List of colorant concentrations.
		initial_K (np.ndarray): Initial guess for absorption coefficients.
		initial_S (np.ndarray): Initial guess for scattering coefficients.
		K_White (np.ndarray): Absorption coefficients for the white component.
		S_White (np.ndarray): Scattering coefficients for the white component.
		col (str): Color, or rather paint, to be optimized.
		visualize (bool): Visualize optimization results, or not.
		K1_white (bool): First Saunderson coefficient for the white tint.
		K2_white (bool): Second Saunderson coefficient for the white tint.


	Returns:
		List[np.ndarray]: Optimized K1, K2, K and S values.
	
	References:
		- Tol, P. 2021. “Colour Schemes.” Technical note SRON/EPS/TN/09-002 3.2. SRON. Available: https://sronpersonalpages.nl/~pault/data/colourschemes.pdf.
	"""
	initial_guess = np.concatenate(([0.03, 0.5], initial_K, initial_S)) #0.03 0.5
	eps = 1e-8 # just to avoid divide by zero error
	#bounds = [(eps, 0.06), (0.1, 0.8)] + [(eps, None)] * (2 * 31)  # K_series, S_series >= 0 # was 0.06
	bounds = [(0.035, 0.06), (0.3, 0.7)] + [(eps, None)] * (2 * 31)  # K_series, S_series >= 0 # was 0.06

	#""" # change for CB
	if includeCB and (col != white_name and col != black_name):
		#df_meas = pd.read_csv("paintmixer/paintmixer_data/Winsor_and_Newton_Professional_Acrylics.csv")
		meas = get_meas(df_meas, **{col: 99, black_name: 1})
	else:
		meas = 0
	#"""

	# Perform the optimization (I tried DE, does not work at all)
	# Compatible with bounds: Nelder-Mead, L-BFGS-B, TNC, SLSQP, Powell, trust-constr, COBYLA, and COBYQA 
	result = minimize(
		objective_function,
		initial_guess,
		args=(measurement_ladder, concentration_ladder, K_White, S_White, K1_white, K2_white, col, meas, white_name, black_name, includeCB,o_KKKS_black),#, meas # change for CB
		method='L-BFGS-B',
		jac='cs',
		bounds=bounds
	)

	"""
	bounds = [(0, 0.05), (0.3, 0.8)] + [(0, 10)] * (2 * 31)  # K_series, S_series >= 0

	result = differential_evolution(objective_function, 
									bounds=bounds, 
									args=(measurement_ladder, concentration_ladder, K_White, S_White),
									strategy='best1bin', 
									tol=1e-8, #1e-3
									popsize = 0.001,
									recombination = 0.05,
									mutation=(0.9, 1.0),
									maxiter=30000,
									x0=initial_guess,
									disp=True)
	"""

	optimized_K1 = result.x[0]
	optimized_K2 = result.x[1]
	optimized_K = result.x[2:2 + 31]
	optimized_S = result.x[2 + 31:]

	print("---- Color: ", col, "----")
	print("optimized_K1:", result.x[0])
	print("optimized_K2:", result.x[1])  

	# calculate the residuals between measurement and model
	total_r = []
	rsme_arr = []
	for i in range(len(measurement_ladder)):
		ym = np.asarray(measurement_ladder[i]).ravel()
		yq = np.asarray(model_function(result.x, concentration_ladder[i], K_White, S_White, K1_white, K2_white)).ravel()
		total_r.append(ym - yq)
		rsme_arr.append(np.sqrt(np.mean((ym - yq) ** 2)))

	R = np.concatenate(total_r)
	bias = R.mean()
	std_dev = np.sqrt(np.mean((R - bias) ** 2)) # population std (1sigma)
	rmse = np.sqrt(np.mean(R ** 2)) # includes bias
	print("RMSE:", rmse)
	#print("Standard Deviation:", std_dev)

	# Plot: For a ladder plot all measurements, inital KS guesses via Oleari and Optimized Values
	if visualize == True:
		fig = plt.figure(figsize=[15/2.54,15/2.54])
		ax = fig.add_subplot(1, 1, 1)

		wavelength = [400, 410, 420, 430, 440, 450, 460, 470, 480, 490, 500, 510, 520, 530, 540, 550, 560, 570, 580, 590, 600, 610, 620, 630, 640, 650, 660, 670, 680, 690, 700]

		# Loop through each dataset in the data array
		#plotcolors = ['b', 'g', 'r', 'c', 'm', 'y', 'k']  # Blue, Green, Red, Cyan, Magenta, Yellow, Black
		plotcolors = ['#CC6677', '#332288', '#DDCC77', '#117733', '#88CCEE', '#882255', '#44AA99', '#999933', '#AA4499'] #tol_muted for colorblind

		for i in range(len(measurement_ladder)):
			plt.plot(wavelength, measurement_ladder[i], color="black")
			model_estimates_ideal = model_function(result.x, concentration_ladder[i], K_White, S_White, K1_white, K2_white)
			model_estimates_guess = model_function(initial_guess, concentration_ladder[i], K_White, S_White, K1_white, K2_white)
			plt.plot(wavelength, model_estimates_ideal, color=plotcolors[i], linestyle='--', linewidth=4)
			plt.plot(wavelength, model_estimates_guess, color=plotcolors[i], linestyle=':', linewidth=4)
		
		# legend of linestyle groups
		ax.plot([], [], color='black', label='measurement')
		ax.plot([], [], color='black', linestyle='--', label='optimized')
		ax.plot([], [], color='black', linestyle=':', label='initial guess')

		ax.legend()
		ax.set_title(str(col), fontsize=16, fontweight='bold')
		ax.text(0.01, 0.98, "ladder RMSE:"+ str(round(result.fun, 4)), color='black', ha='left', va='top', transform=ax.transAxes)
		plt.grid('on')
		ax.set_ylabel('reflectance factor')
		ax.set_xlabel('wavelength in nm')
		plt.xlim(400,700)
		plt.ylim(0,1)

		"""# to export the plots
		full_path = os.path.join(os.path.dirname(os.path.realpath(__file__)), f"{str(col)}.pdf")
		plt.savefig(full_path, bbox_inches='tight', pad_inches=0.05, transparent=True)
		#"""
		plt.show()



		# plot ks
		fig, ax1 = plt.subplots(figsize=[7.5/2.54,7.5/2.54])
		ax1.plot(wavelength, optimized_K, color=plotcolors[1], label="K")
		ax1.set_ylabel('K', color=plotcolors[1])
		ax1.tick_params(axis='y', labelcolor=plotcolors[1])

		ax2 = ax1.twinx()           # share x, separate y
		ax2.plot(wavelength, optimized_S, color=plotcolors[0], label='S')
		ax2.set_ylabel('S', color=plotcolors[0])
		ax2.tick_params(axis='y', labelcolor=plotcolors[0])

		ax1.set_xlabel('wavelength in nm')
		plt.xlim(400,700)
		ax1.set_title(str(col)+"\nK1:"+ str(round(optimized_K1, 3))+"; K2:"+ str(round(optimized_K2, 3)), fontsize=16, fontweight='bold')
		
		"""# to export the plots
		full_path = os.path.join(os.path.dirname(os.path.realpath(__file__)), f"{str(col)}_KS.pdf")
		plt.savefig(full_path, bbox_inches='tight', pad_inches=0.05, transparent=True)
		#"""
		plt.show()


	return [optimized_K1, optimized_K2, optimized_K, optimized_S], [result.fun, R]

def get_ladder(df: Any, input_column: str, white_name: str) -> Tuple[List[List[float]], List[float]]:
	"""
	Retrieve the measurement and concentration ladder from the dataframe based on the input column.

	Args:
		df (Any): DataFrame containing the measurements.
		input_column (str): The input column to filter on.

	Returns:
		Tuple[List[List[float]], List[float]]: Measurement ladder and concentration list.
	"""
	# Ensure the input column exists and 'white' exists in the DataFrame
	if white_name not in df.columns or input_column not in df.columns:
		return []
   
	columns_from_34 = df.columns[34:] # you need the right input csv for this ofc

	# Create a mask that checks for rows where only 'white' and input_column have values
	condition_value_columns = (
		((df[white_name].notna() & df[white_name].astype(bool)) | #  # 'white' has a value
		(df[input_column].notna() & df[input_column].astype(bool))) #| # input_column has a value
		#(df[input_column] == 100)
	)
	
	other_columns = [col for col in columns_from_34 if col not in [white_name, input_column]]
	condition_no_other_values = (df[other_columns].isna()).all(axis=1)


	condition = condition_value_columns & condition_no_other_values

	# Filter the rows where the condition is true
	matching_rows = df[condition]

	# return the values from columns 3 to 34 for the matching rows
	return [[row[3:34].tolist() for _, row in matching_rows.iterrows()], [0 if np.isnan(row[input_column]) else row[input_column] / 100 for _, row in matching_rows.iterrows()]] # measurement_list, concentration_list

def get_meas(df_meas: pd.DataFrame, **color_filters: Any) -> np.ndarray:
	"""
	Filter the dataframe based on color-based keyword arguments and return specific measurements.

	Args:
		df_meas (pd.DataFrame): The input dataframe containing measurements.
		**color_filters: Arbitrary keyword arguments where keys are column names (colors) 
						 and values are the corresponding values to filter by.

	Returns:
		np.ndarray: Values from columns 3 to 34 for the matching row.

	Raises:
		ValueError: If no matching measurement is found.
	"""

	query_string = ' and '.join([f'({key} == {val})' for key, val in color_filters.items()])

	row_index = df_meas.query(query_string).index
	
	columns_to_select = df_meas.iloc[:, 3:34]

	
	if not row_index.empty:
		return columns_to_select.loc[row_index].iloc[0].to_numpy()
	else:    
		raise ValueError("Error: This measurement does not seem to exist.")

def generate_KS_dict(meas_path: str = None, white_name: str = None, black_name: str = None, visualize: bool = True, save_dict: bool = False, **kwargs) -> Dict[str, Dict[str, np.ndarray]]:
	"""
	Generates K and S values for colorants from the measurement data.

	Args:
		meas_path (str): Path to the measurement file.
		white_name (str): Column name for the white component. Must be first colorant column.
		black_name (str): Column name for the black component.
		visualize (bool): Whether to visualize the results (default: False).

	Returns:
		Dict[str, Dict[str, np.ndarray]]: Dictionary containing K and S values for each colorant.

	Raises:
		ValueError: If the required columns for white or black are not found.
	"""
	start = time.time()
	df_meas = pd.read_csv(meas_path)
	# Check if required columns exist
	if white_name not in df_meas.columns or black_name not in df_meas.columns:
		raise ValueError("White or black column name not found in dataframe.")
	
	results = {}
	KS_dict_error = []

	includeCB = kwargs.get('includeCB', False)

	if (df_meas[white_name] == 100).any():
		if (df_meas[black_name] == 100).any():
		# Check for the condition where white is 97 and black is 3
			if ((df_meas[white_name] == 97) & (df_meas[black_name] == 3)).any():
				bw_KS_oleari = KS_bw( # return [K_white, S_white, K_black, S_black]
								get_meas(df_meas, **{black_name: 100}),
								get_meas(df_meas, **{white_name: 97, black_name: 3}),
								get_meas(df_meas, **{white_name: 100}),
								0.03)
				results[white_name] = {"K_value": bw_KS_oleari[0], "S_value": bw_KS_oleari[1]}
				#print("White and Black:") # what paints are we calculating?
				o_KKKS_white, o_KKKS_white_error = optimized_KS(*get_ladder(df_meas, black_name, white_name), 
											bw_KS_oleari[2],bw_KS_oleari[3],*bw_KS_oleari[0:2],white_name, visualize, 0,0, white_name, black_name, df_meas,includeCB)
				o_KKKS_black, o_KKKS_black_error = optimized_KS(*get_ladder(df_meas, black_name, white_name), 
											bw_KS_oleari[2],bw_KS_oleari[3],*bw_KS_oleari[0:2],black_name, visualize, o_KKKS_white[0],o_KKKS_white[1], white_name, black_name, df_meas,includeCB)
				results[black_name] = {"K_value": o_KKKS_black[2], "S_value": o_KKKS_black[3],"K1": o_KKKS_black[0], "K2": o_KKKS_black[1]}
				results[white_name] = {"K_value": bw_KS_oleari[0], "S_value": bw_KS_oleari[1],"K1": o_KKKS_white[0], "K2": o_KKKS_white[1]} # append the calculated K1 and K2 for white 
				KS_dict_error.append(o_KKKS_black_error)
	else:
		raise ValueError("White and black were not calculated.")

	# Iterate over all columns after column 34, excluding white and black
	for col in df_meas.columns[34:]:
		if col == white_name or col == black_name:
			continue
		
		condition1 = ((df_meas[white_name] == 75) & (df_meas[col] == 25)).any()
		condition2 = ((df_meas[col] == 99) & (df_meas[black_name] == 1)).any()
		
		if condition1 and condition2:
			# dictionary unpacking to dynamically create keyword arguments 
			color_oleari = KS_color(*bw_KS_oleari,                                
							get_meas(df_meas, **{col: 25, white_name: 75}), 
							get_meas(df_meas, **{col: 99, black_name: 1}),
							0.25, 0.99)
			color_result, color_result_error = optimized_KS(measurement_ladder=get_ladder(df_meas, col, white_name)[0],concentration_ladder=get_ladder(df_meas, col, white_name)[1],initial_K=color_oleari[0],initial_S=color_oleari[1],K_White=bw_KS_oleari[0], S_White=bw_KS_oleari[1],col=str(col), visualize=visualize,K1_white=o_KKKS_white[0],K2_white=o_KKKS_white[1], white_name=white_name, black_name=black_name, df_meas=df_meas,includeCB=includeCB, o_KKKS_black=o_KKKS_black) #o_KKKS_black

			results[col] = {"K_value": color_result[2], "S_value": color_result[3], "K1":color_result[0], "K2":color_result[1]}
			KS_dict_error.append(color_result_error)

	print("--------------- Summary ---------------")

	if save_dict == True:
		if includeCB:
			out_suffix = "_KS_dict_includeCB.pkl" 
		else:
			out_suffix = "_KS_dict.pkl" 
		dirpath = os.path.dirname(meas_path) or "."
		base = os.path.splitext(os.path.basename(meas_path))[0]
		os.makedirs(dirpath, exist_ok=True)
		out_filename = base + out_suffix
		out_path = os.path.join(dirpath, out_filename)

		with open(out_path, "wb") as f:
			pickle.dump(results, f, protocol=pickle.HIGHEST_PROTOCOL)

		print("Saved:", out_path)

	# calculate residuals for all colorants 
	R = np.concatenate([x[1] for x in KS_dict_error])
	bias = R.mean()
	rmse = np.sqrt(np.mean(R ** 2)) # includes bias
	std_dev = np.sqrt(np.mean((R - bias) ** 2)) # population std (1sigma) (== np.std())
	print("Fit mean for KS_dict: ", bias, " pm ", std_dev)
	print("Fit RMSE for KS_dict: ", rmse)
	elapsed = time.time() - start
	print("Elapsed wall time:", elapsed)
	return results