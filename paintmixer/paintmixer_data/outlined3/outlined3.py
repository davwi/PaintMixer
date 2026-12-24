#!/usr/bin/env python3
# -*- coding: utf-8 -*-
""" 
Outlined3 for GIMP3; Create the outlines for the indexed version of an image. Create "paint by numbers" image.

- Version: 2
- Date: 20261120
- Author: David Wittig
- License: AGPL-3.0

You can find useful documentation for writing gimp3 plug-ins at https://lazka.github.io/pgi-docs/#Gimp-3.0/ and https://gegl.org/operations/ and https://codecave.org/gegl/api.html
See also: https://github.com/daniel-munro/pbnify/blob/master/scripts/controllers/main.js

Install additional python packages with `sudo apt install python3-pip` and `python3 -m pip install opencv-python --target="$HOME/.config/GIMP/3.0/plug-ins/outlined3/deps" --break-system-packages`
Usage: Place this file in the plug-ins folder accordingly. Open gimp and apply the plugin. If gimp is already running, please close it, because the way this plugin gets the colormap does not allow for many opened/closed images...

  ```
  ~/.config/GIMP/3.0/plug-ins/
	  outlined3/
		  outlined3.py
		  /deps
  ```
"""
import gi #PyGObject package for plug-in UI 
import sys
import os

# This dynamically finds the 'deps' folder located in the exact same directory as this script.
current_dir = os.path.dirname(os.path.abspath(__file__))
deps_dir = os.path.join(current_dir, "deps")

# Insert the deps directory at the front of search path
if deps_dir not in sys.path:
  sys.path.insert(0, deps_dir)

# Default path for characterization database
from pathlib import Path
plugin_dir = Path(__file__).resolve().parent
file_path = plugin_dir / "deps/paintmixer/paintmixer_data/Winsor_and_Newton_Professional_Acrylics_KS_dict_includeCB.pkl"
colorant_characterization_default_path = str(file_path)

# load cv2 and numpy directly from deps folder
import cv2 # OpenCV (Open Source Computer Vision) package for image processing tasks
import numpy as np
from paintmixer.unmix import calc_results_unmix, load_KS_dict # install with .[full]
from paintmixer.characterization import generate_KS_dict

gi.require_version('Gimp', '3.0')
from gi.repository import Gimp
gi.require_version('GimpUi', '3.0')
from gi.repository import GimpUi
from gi.repository import GObject
from gi.repository import GLib
from gi.repository import Gtk
from gi.repository import Gio
from gi.repository import Gegl


plug_in_proc   = "plug-in-davwi-outlined3"
plug_in_binary = "outlined3"

def outlined3_run(procedure, run_mode, image, drawables, config, data):
  # because we want to manipulate a single active layer, we should see it that is what was selected
  # ref: https://developer.gimp.org/resource/writing-a-plug-in/tutorial-python/
  if len(drawables) > 1:
    return procedure.new_return_values (Gimp.PDBStatusType.CALLING_ERROR,GLib.Error(f"Procedure '{plug_in_proc}' works with zero or one layer."))
  elif len(drawables) == 1:
    if not isinstance(drawables[0], Gimp.Layer):
      return procedure.new_return_values (Gimp.PDBStatusType.CALLING_ERROR,GLib.Error(f"Procedure '{plug_in_proc}' works with layers only."))

  # we want to get the user input via the UI and assign them to variables
  # ref: https://developer.gimp.org/resource/writing-a-plug-in/tutorial-python/
  if run_mode == Gimp.RunMode.INTERACTIVE:
    GimpUi.init(plug_in_binary)
    dialog = GimpUi.ProcedureDialog.new(procedure, config, "outlined3 plug-in")
    box = dialog.fill_box("size-box", ["font-size", "font-unit"])
    box.set_orientation (Gtk.Orientation.HORIZONTAL)
    dialog.fill_frame("size-frame", "compute-size", True, "size-box")
    dialog.fill(["text", "numcols", "kernel_blur_factor", "svg_filepath", "paintmixer_bool", "colorant_characterization", "illuminant", "material", "scale_error_in_gram", "white_name", "black_name", "reference_name", "K_inst","size-frame"])
    if not dialog.run():
      dialog.destroy()
      return procedure.new_return_values(Gimp.PDBStatusType.CANCEL, None)
    else:
      dialog.destroy()

  numcols           = config.get_property('numcols')
  kernel_blur_factor= config.get_property('kernel_blur_factor')
  K_inst       = config.get_property('K_inst')
  svg_filepath      = config.get_property('svg_filepath')
  colorant_characterization = config.get_property('colorant_characterization')
  illuminant        = config.get_property('illuminant')
  material          = config.get_property('material')
  scale_error_in_gram = config.get_property('scale_error_in_gram')
  white_name        = config.get_property('white_name')
  black_name       = config.get_property('black_name')
  reference_name        = config.get_property('reference_name')
  paintmixer_bool = config.get_property('paintmixer_bool')

  Gimp.message("outline3 start.")

  def create_rgba_layer(layer_name, rgba_bytes, is_visible=True):
    """
    Creates a new image layer from a buffer. 
    """
    new_layer = Gimp.Layer.new(image, layer_name, width, height, Gimp.ImageType.RGBA_IMAGE, 100, Gimp.LayerMode.NORMAL)  
    image.insert_layer(new_layer, None, -1)
    new_layer.set_visible(is_visible)
    new_layer.get_buffer().set(rect, "RGBA u8", rgba_bytes) # RGBA is linear, whereas R'G'B'A is gamma corrected. gegl needs it linear 
    new_layer.get_buffer().flush()

  # ---------------------------------------------------------
  # STANDARDIZE GIMP CANVAS SIZE
  # ---------------------------------------------------------
  # needlessly large reference images take up compute for no good reason
  current_width = image.get_width()
  current_height = image.get_height()
  current_pixels = current_width * current_height  
  
  TARGET_PIXELS = 3_000_000

  if current_pixels > TARGET_PIXELS:
    scale_factor = (TARGET_PIXELS / current_pixels) ** 0.5
    new_width = int(current_width * scale_factor)
    new_height = int(current_height * scale_factor)
    image.scale(new_width, new_height)
    Gimp.message(f"Canvas scaled down to {new_width}x{new_height} to optimize Paint by Numbers generation.")
    width = new_width
    height = new_height
  else:
    width = current_width
    height = current_height

  pixels_sum = width * height
  dimensions_cm2 = (width / (image.get_resolution()[1] / 2.54)) * (height / (image.get_resolution()[2] / 2.54))

  # ---------------------------------------------------------
  # PRESERVE ORIGINAL LAYER
  # ---------------------------------------------------------
  # to see the processing history, we retain the original image
  original_layer = drawables[0] # GIMP object
  width = original_layer.get_width()
  height = original_layer.get_height()
  rect = Gegl.Rectangle.new(0, 0, width, height)
  original_buffer = original_layer.get_buffer() # GEGL object
  original_pixels = original_buffer.get(rect, 1.0, "R'G'B'A u8", Gegl.AbyssPolicy.NONE) # static copy of gegl object as bytes
  img_rgba_original = np.frombuffer(original_pixels, dtype=np.uint8).reshape((height, width, 4)) # np array (height, width, 4)

  # define drawable layer
  drawable = drawables[0]
  drawables = [drawable]

  # ---------------------------------------------------------
  # GIMP INDEXING AND INITIAL BLUR FROM ORIGINAL LAYER
  # ---------------------------------------------------------
  # the quantization step is done in a separate image object to not lose the original image 
  temp_image = image.duplicate()
  temp_layer = temp_image.get_selected_layers()[0]

  """ optionally use gaussian blur
  # apply gaussian blur filter
  proc_gauss = Gimp.DrawableFilter.new(temp_layer, "gegl:gaussian-blur-selective", "")
  config_gauss = proc_gauss.get_config()
  config_gauss.set_property('blur-radius', radius)
  config_gauss.set_property('max-delta', max_delta)
  proc_gauss.update()
  temp_layer.merge_filters()
  """
  # convert to indexed and store in buffer for extraction
  proc_indexed = temp_image.convert_indexed(Gimp.ConvertDitherType.NONE, Gimp.ConvertPaletteType.GENERATE,numcols,False, False, "")
  new_layer = Gimp.Layer.new_from_drawable(temp_layer, image)
  new_layer.set_name("Quantized_Result")
  image.insert_layer(new_layer, None, -1) # with -1, layer is inserted above the active layer which is the original layer
  buffer = new_layer.get_buffer()
  width = new_layer.get_width()
  height = new_layer.get_height()
  rect = Gegl.Rectangle.new(0, 0, width, height)
  pixels_bytes = buffer.get(rect, 1.0, "R'G'B' u8", Gegl.AbyssPolicy.NONE)
  temp_image.delete() # delete the duplicate image
  pixel_data = np.frombuffer(pixels_bytes, dtype=np.uint8).reshape((-1, 3))

  # get unique colors and their pixel counts
  centers, counts = np.unique(pixel_data, axis=0, return_counts=True)
  colors_hexarray = []
  pixel_counts = []

  # convert to hex as this is the input for paintmixer
  for i, rgb in enumerate(centers):
    r, g, b = rgb
    hex_code = f"#{r:02X}{g:02X}{b:02X}"
    colors_hexarray.append(hex_code)
    pixel_counts.append(int(counts[i]))

  # display results in GIMP error log to be copied
  Gimp.message(f"Extracted Hex Palette: {colors_hexarray}")
  Gimp.message(f"Extracted Pixel Counts: {pixel_counts}")

  # ---------------------------------------------------------
  # ASSIGN ID TO EACH PIXEL BASED ON QUANTIZED LAYER 
  # ---------------------------------------------------------
  def hex_to_rgb(hex_code):
    """convert sRGB to hex color"""
    hex_code = hex_code.strip().lstrip('#')
    return tuple(int(hex_code[i:i+2], 16) for i in (0, 2, 4))

  # for each pixel, determine the matching index from the quantized colormap
  color_to_id = {hex_to_rgb(h): i + 1 for i, h in enumerate(colors_hexarray)} # dict comprehension with hex color and colormap index
  buffer = new_layer.get_buffer() # pull the buffer from the new layer (quantized), not drawables[0] (original)
  width = new_layer.get_width()
  height = new_layer.get_height()
  rect = Gegl.Rectangle.new(0, 0, width, height)
  pixels_bytes = buffer.get(rect, 1.0, "R'G'B' u8", Gegl.AbyssPolicy.NONE)
  img_rgb = np.frombuffer(pixels_bytes, dtype=np.uint8).reshape((height, width, 3))
  id_matrix = np.zeros((height, width), dtype=np.uint8)
  for rgb, c_id in color_to_id.items():
    # use a small tolerance just in case GIMP shifts the values slightly
    lower = np.array(rgb) - 1
    upper = np.array(rgb) + 1
    mask = cv2.inRange(img_rgb, lower, upper) # inRange uses 0-255 range where 0 is black and so on
    # for the buffer img_rgb, if the pixel value is inRange of rgb (true => nonzero), the coordinate is assigned c_id
    id_matrix[mask > 0] = c_id # boolean indexing

  # ---------------------------------------------------------
  # morphological transformation OF QUANTIZED IMAGE
  # ---------------------------------------------------------
  # copy to avoid modifying the matrix mid-loop
  smoothed_matrix = id_matrix.copy()
  kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (kernel_blur_factor, kernel_blur_factor)) # define "tooltip" for the operation
  
  # we use closing and opening to clean the binary masks for each ID, so we reduce holes and orphans
  # https://docs.opencv.org/4.x/d9/d61/tutorial_py_morphological_ops.html
  for c_id in range(1, len(colors_hexarray) + 1):
    binary_mask = np.uint8(id_matrix == c_id) * 255
    if np.any(binary_mask):
      cleaned_mask = cv2.morphologyEx(binary_mask, cv2.MORPH_CLOSE, kernel)
      cleaned_mask = cv2.morphologyEx(cleaned_mask, cv2.MORPH_OPEN, kernel)
      smoothed_matrix[cleaned_mask == 255] = c_id

  gaps = (smoothed_matrix == 0) # if pixels are overlooked fill gaps with original IDs
  smoothed_matrix[gaps] = id_matrix[gaps]
  min_area = 10 # minimum area for a separate area to exist
  
  # erase tiny areas by setting them to 0 (holes)
  for c_id in range(1, len(colors_hexarray) + 1):
    color_mask = np.uint8(smoothed_matrix == c_id)
    if not np.any(color_mask): continue
    num_labels, labels, stats, centroids = cv2.connectedComponentsWithStats(color_mask, connectivity=4)# connectivity=4 does not include diagonals because if it only touches on diagonals, it should be separate anyways
    for i in range(1, num_labels):
      if stats[i, cv2.CC_STAT_AREA] < min_area:
        smoothed_matrix[labels == i] = 0

  # Fill the holes with the nearest neighbor's color by pulling colors inward from the edges of the holes until filled
  missing_mask = (smoothed_matrix == 0)
  while np.any(missing_mask):
    padded = np.pad(smoothed_matrix, 1, mode='edge')
    up = padded[2:, 1:-1]
    down = padded[:-2, 1:-1]
    left = padded[1:-1, 2:]
    right = padded[1:-1, :-2]
    neighbors = np.maximum.reduce([up, down, left, right])
    smoothed_matrix[missing_mask] = neighbors[missing_mask]
    missing_mask = (smoothed_matrix == 0)

  # ---------------------------------------------------------
  # EXTRACT OUTLINES FROM THE SMOOTHED MATRIX TO SEPARATE LAYER
  # ---------------------------------------------------------
  # Detect edges by checking if a pixel differs from its right or bottom neighbor
  # only two sides because we do not need to detect a border twice
  # leaves a 1 pixel border, but prevents out-of-bounds error
  # array shift allows vectorization, is thus faster than Canny or Sobel algorithms for edge detection [citation needed]
  edges = np.zeros((height, width), dtype=bool)
  edges[:, :-1] = (smoothed_matrix[:, :-1] != smoothed_matrix[:, 1:]) # first check if the pixel to the right is unequal, if true we have an edge. then or_equal |= switches that pixel in edges[:, :-1] to true, because edges is a matrix of zeros (|= not required)
  edges[:-1, :] |= (smoothed_matrix[:-1, :] != smoothed_matrix[1:, :]) # now we check bottom direction. We use |= so we do not overwrite the first mask values 
  
  # Create a transparent layer for the outlines
  outline_rgba = np.zeros((height, width, 4), dtype=np.uint8)
  outline_rgba[edges == 1] = (0, 0, 0, 255) # Black lines when true

  create_rgba_layer("Smoothed_Outlines", outline_rgba.tobytes(), is_visible=True)

  # ---------------------------------------------------------
  #  GIVE NUMBERED LABELS TO EACH ISLAND IN SEPARATE LAYER
  # ---------------------------------------------------------
  label_locations = []
  
  # for every indexed color, get the islands and add a label at the center of the island
  # distance transform assigns each pixel in the island_mask how far it is from the border of the island
  # distance transform is better than finding the center, because some shapes have a center outside of themselves
  # minMaxLoc finds the pixel that is the most interior for that island
  # that location is stored for the label layer
  for c_id in range(1, len(colors_hexarray) + 1):
    color_mask = np.uint8(smoothed_matrix == c_id)
    if not np.any(color_mask): continue  
    num_labels, labels, stats, centroids = cv2.connectedComponentsWithStats(color_mask, connectivity=4)
    for i in range(1, num_labels):
      if stats[i, cv2.CC_STAT_AREA] < min_area: continue # no number for island under these number of pixels
      island_mask = np.uint8(labels == i)
      dist_transform = cv2.distanceTransform(island_mask, cv2.DIST_L2, 3)
      min_val, max_val, min_loc, max_loc = cv2.minMaxLoc(dist_transform)
      if max_val > 3: # label if the radius is at least 4 pixels, else its too small/thin
        label_locations.append((max_loc[0], max_loc[1], str(c_id), max_val))

  label_layer_data = np.zeros((height, width, 4), dtype=np.uint8)
  
  # base the label size on how interior the value is/how much space there is
  for x, y, text, max_radius in label_locations:
    target_px = int(max_radius * 1.2)
    target_px = max(6, min(target_px, 40)) 
    font_scale = cv2.getFontScaleFromHeight(cv2.FONT_HERSHEY_SIMPLEX, target_px, 1)
    (w, h_text), baseline = cv2.getTextSize(text, cv2.FONT_HERSHEY_SIMPLEX, font_scale, 1)
    padding = 2
    half_w = w / 2.0
    half_h = h_text / 2.0
    labels_safe_center_x = np.clip(x, padding + half_w, width - padding - half_w)
    labels_safe_center_y = np.clip(y, padding + half_h, height - padding - half_h)
    text_pos = (int(labels_safe_center_x - half_w), int(labels_safe_center_y + half_h)) # cv2 textlabel is bottomright
    cv2.putText(label_layer_data, text, text_pos, cv2.FONT_HERSHEY_SIMPLEX, font_scale, (255, 0, 0, 255), 1, cv2.LINE_AA) # red label

  create_rgba_layer("Paint_Labels", label_layer_data.tobytes(), is_visible=True)

  # ---------------------------------------------------------
  # SMOOTHED TEMPLATE COLOR LAYER
  # ---------------------------------------------------------
  filtered_color_rgba = np.zeros((height, width, 4), dtype=np.uint8)

  def hex_to_rgba_linear(hex_code):
    h = hex_code.lstrip('#')
    r, g, b = (int(h[i:i+2], 16) for i in (0, 2, 4))
    r_lin = int(((r / 255.0) ** 2.2) * 255)
    g_lin = int(((g / 255.0) ** 2.2) * 255)
    b_lin = int(((b / 255.0) ** 2.2) * 255)
    return (r_lin, g_lin, b_lin, 255)

  # for each indexed color, if the color is in smoothed_matrix at a pixel, replace the label with the color again
  for i, hex_code in enumerate(colors_hexarray):
    c_id = i + 1
    color_rgba = hex_to_rgba_linear(hex_code) # gegl takes linear rgba 
    filtered_color_rgba[smoothed_matrix == c_id] = color_rgba

  # from that color matrix, create a gegl layer
  original_rgba_array = np.frombuffer(original_pixels, dtype=np.uint8).reshape((height, width, 4))
  original_alpha = original_rgba_array[:, :, 3]
  filtered_color_rgba[:, :, 3] = original_alpha
  create_rgba_layer("Filtered_Colors", filtered_color_rgba.tobytes(), is_visible=True)

  # ---------------------------------------------------------
  # COLOR PALETTE LEGEND LAYER
  # ---------------------------------------------------------
  legend_rgba = np.zeros((height, width, 4), dtype=np.uint8)
  
  def hex_to_rgba_tuple(hex_code):
    h = hex_code.lstrip('#')
    return tuple(int(h[i:i+2], 16) for i in (0, 2, 4)) + (255,)

  # placement and size
  box_size = int(height * 0.04)
  padding = 10
  x_start = 20
  y_start = 20
  curr_x = x_start
  curr_y = y_start

  for i, val in enumerate(colors_hexarray):
    c_id = i + 1
    color_rgba = hex_to_rgba_tuple(val)
    if curr_y + box_size + padding > height:
      curr_y = y_start
      curr_x += 150 # Move to next column
        
    top_left = (curr_x, curr_y)
    bottom_right = (curr_x + box_size, curr_y + box_size)
    cv2.rectangle(legend_rgba, top_left, bottom_right, color_rgba, -1)
    cv2.rectangle(legend_rgba, top_left, bottom_right, (0, 0, 0, 255), 2)
    target_px = max(10, int(height * 0.015)) 
    font_scale = cv2.getFontScaleFromHeight(cv2.FONT_HERSHEY_SIMPLEX, target_px, 1)
    text_pos = (curr_x + box_size + 10, curr_y + int(box_size * 0.8))
    cv2.putText(legend_rgba, f"{c_id}", text_pos, cv2.FONT_HERSHEY_SIMPLEX, font_scale, (255, 0, 0, 255), 2, cv2.LINE_AA)  
    curr_y += box_size + padding

  def create_rgba_layer_legend(layer_name, rgba_bytes, is_visible=True):
    """
    Creates a new image layer from a buffer. 
    """
    new_layer = Gimp.Layer.new(image, layer_name, width, height, Gimp.ImageType.RGBA_IMAGE, 100, Gimp.LayerMode.NORMAL)  
    image.insert_layer(new_layer, None, -1)
    new_layer.set_visible(is_visible)
    new_layer.get_buffer().set(rect, "R'G'B'A u8", rgba_bytes) # RGBA is linear, whereas R'G'B'A is gamma corrected. gegl needs it linear 
    new_layer.get_buffer().flush()

  create_rgba_layer_legend("Color_Palette_Legend", legend_rgba.tobytes(), is_visible=True) 

  # ---------------------------------------------------------
  # ERROR HEATMAP LAYERS
  # ---------------------------------------------------------
  def delta_e_2000_np(lab1, lab2):
    """
    vectorized DE2000 calculation for numpy arrays of shape (H, W, 3)
    ref : https://hajim.rochester.edu/ece/sites/gsharma/ciede2000/ciede2000noteCRNA.pdf or https://doi.org/10.1002/col.20070
    In the paintmixer we use the standard scalar version of this metric, which is not a problem, since we only calculate one pair at a time. In fact, vectorized version was found to be a little slower. However here, we calculate all pixels at once, so the vectorized version it the only reasonable option. Scalar version is insanely slow. Therefore we use a different function here, compared to the paintmixerpackage. Results were compared and found to be the same.
    """
    kL, kC, kH = 1, 1, 1
    L1, a1, b1 = lab1[..., 0], lab1[..., 1], lab1[..., 2]
    L2, a2, b2 = lab2[..., 0], lab2[..., 1], lab2[..., 2]

    # 1. Calculate Ci_p, hi_p
    C1 = np.sqrt(a1**2 + b1**2)
    C2 = np.sqrt(a2**2 + b2**2)
    mean_C = (C1 + C2) / 2    
    G = 0.5 * (1 - np.sqrt(mean_C**7 / (mean_C**7 + 25**7)))   
    a1_p = (1 + G) * a1
    a2_p = (1 + G) * a2  
    C1_p = np.sqrt(a1_p**2 + b1**2)
    C2_p = np.sqrt(a2_p**2 + b2**2)
    h1_p = np.degrees(np.arctan2(b1, a1_p)) % 360 # % 360 covers the case b1=a1_p=0
    h2_p = np.degrees(np.arctan2(b2, a2_p)) % 360 

    # 2. Calc dL_p, dC_p , dH_p 
    dL_p = L2 - L1
    dC_p = C2_p - C1_p
    h_diff = h2_p - h1_p
    h_sum = h1_p + h2_p
    dh_p_conditions = [
      (C1_p * C2_p == 0),
      (np.abs(h_diff) <= 180) & (C1_p * C2_p != 0), # & is elementwise whereas "and" works on the whole which does not make sense
      (h_diff > 180) & (C1_p * C2_p != 0),
      (h_diff < -180) & (C1_p * C2_p != 0)
    ]
    dh_p_choices = [
      0, 
      h_diff, 
      h_diff - 360, 
      h_diff + 360
    ]  
    dh_p = np.select(dh_p_conditions, dh_p_choices)
    dH_p = 2 * np.sqrt(C1_p * C2_p) * np.sin(np.radians(dh_p / 2))

    # 3. Calculate DE2000
    mean_L_p = (L1 + L2) / 2
    mean_C_p = (C1_p + C2_p) / 2
    mean_h_conditions = [
      (C1_p * C2_p == 0),
      (np.abs(h_diff) <= 180) & (C1_p * C2_p != 0),
      (np.abs(h_diff) > 180) & (h_sum < 360) & (C1_p * C2_p != 0),
      (np.abs(h_diff) > 180) & (h_sum >= 360) & (C1_p * C2_p != 0)
    ]
    mean_h_choices = [
      h_sum, 
      h_sum / 2, 
      (h_sum + 360) / 2, 
      (h_sum - 360) / 2
    ]
    mean_h_p = np.select(mean_h_conditions, mean_h_choices)
    T = (1 - 0.17 * np.cos(np.radians(mean_h_p - 30)) +
             0.24 * np.cos(np.radians(2 * mean_h_p)) +
             0.32 * np.cos(np.radians(3 * mean_h_p + 6)) -
             0.20 * np.cos(np.radians(4 * mean_h_p - 63))) 
    d_theta = 30 * np.exp(-((mean_h_p - 275) / 25)**2)
    S_L = 1 + (0.015 * (mean_L_p - 50)**2) / np.sqrt(20 + (mean_L_p - 50)**2)
    S_C = 1 + 0.045 * mean_C_p
    S_H = 1 + 0.015 * mean_C_p * T
    R_C = 2 * np.sqrt(mean_C_p**7 / (mean_C_p**7 + 25**7))
    R_T = -R_C * np.sin(np.radians(2 * d_theta))
    result = np.sqrt((dL_p / (kL * S_L))**2 + 
                    (dC_p / (kC * S_C))**2 + 
                    (dH_p / (kH * S_H))**2 + 
                    R_T * (dC_p / (kC * S_C)) * (dH_p / (kH * S_H)))
    return result

  def generate_error_heatmap_lab(ref_rgb, compare_matrix, alpha_mask, layer_title, colors_hexarray):
    """Generate heatmap"""
    reconstructed_rgb = np.zeros((height, width, 3), dtype=np.uint8)
    id_to_color = {i + 1: hex_to_rgb(h) for i, h in enumerate(colors_hexarray)} # find id for quantized colors
    for i, rgb in id_to_color.items():
        reconstructed_rgb[compare_matrix == i] = rgb

    # Converting to float32 (0.0 - 1.0) ensures standard Lab ranges
    ref_float = ref_rgb.astype(np.float32) / 255.0
    ref_lab = cv2.cvtColor(ref_float, cv2.COLOR_RGB2Lab)
    reconstruction_float = reconstructed_rgb.astype(np.float32) / 255.0
    reconstruction_lab = cv2.cvtColor(reconstruction_float, cv2.COLOR_RGB2Lab)
    
    # calculate color difference
    delta_e = delta_e_2000_np(ref_lab, reconstruction_lab)
    delta_e[alpha_mask == 0] = 0.0 # zero out the error in transparent areas so they don't skew the math
    visible_mask = (alpha_mask > 0) # calculate mean using visible pixels
    if np.any(visible_mask):
      mean_delta_e = np.mean(delta_e[visible_mask])
    else:
      mean_delta_e = 0.0

    # generate heatmap
    threshold = 10.0 # Anything above DE00 of 10 will be max color intensity
    heatmap_norm = np.clip(delta_e * (255 / threshold), 0, 255).astype(np.uint8)
    heatmap_bgr = cv2.applyColorMap(heatmap_norm, cv2.COLORMAP_JET)
    heatmap_rgba = cv2.cvtColor(heatmap_bgr, cv2.COLOR_BGR2RGBA)
    heatmap_rgba[:, :, 3] = alpha_mask # Apply the original transparency to the generated heatmap layer
    full_layer_name = f"{layer_title}_Mean_DE00_{mean_delta_e:.2f}"
    create_rgba_layer(full_layer_name, heatmap_rgba.tobytes(), is_visible=True)

  generate_error_heatmap_lab(ref_rgb=img_rgb, compare_matrix=smoothed_matrix, alpha_mask=original_alpha, layer_title="Smoothing_Loss", colors_hexarray=colors_hexarray)
  generate_error_heatmap_lab(ref_rgb=img_rgba_original[:, :, :3], compare_matrix=id_matrix, alpha_mask=original_alpha, layer_title="Quantization_Error", colors_hexarray=colors_hexarray) # remove alpha channel
  generate_error_heatmap_lab(ref_rgb=img_rgba_original[:, :, :3], compare_matrix=smoothed_matrix, alpha_mask=original_alpha, layer_title="Original_to_Smoothed_Image", colors_hexarray=colors_hexarray) # remove alpha channel
  # ---------------------------------------------------------
  # SVG EXPORT
  # ---------------------------------------------------------
  # if we want to print the outline as painting reference, we should get a vectorized graphic for scaling
  
  if svg_filepath and svg_filepath.strip() != "": # provide a path and the svg generation is performed
    svg_elements = []
    svg_elements.append(f'<svg width="{width}" height="{height}" xmlns="http://www.w3.org/2000/svg">')
    svg_elements.append(f'<rect width="{width}" height="{height}" fill="white"/>') # white background

    edge_mask = edges.astype(np.uint8) * 255 # convert outline to cv2 compatible mask in range 0-255
    contours, _ = cv2.findContours(edge_mask, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE) # RETR_LIST finds all lines
    for cnt in contours:
      if len(cnt) < 2: continue # a line needs two points   
      path_data = "M " + " L ".join([f"{pt[0][0]},{pt[0][1]}" for pt in cnt])# + " Z"
      svg_elements.append(f'<path d="{path_data}" stroke="gray" stroke-width="1" fill="none"/>')

    # reuse text label locations from the numbered labels layer
    for x, y, text, max_radius in label_locations:
      target_px = int(max_radius * 1.2)
      target_px = max(6, min(target_px, 40)) 
      font_scale = cv2.getFontScaleFromHeight(cv2.FONT_HERSHEY_SIMPLEX, target_px, 1)
      (w, h_text), baseline = cv2.getTextSize(text, cv2.FONT_HERSHEY_SIMPLEX, font_scale, 1)
      padding = 2
      half_w = w / 2.0
      half_h = h_text / 2.0
      labels_safe_center_x = np.clip(x, padding + half_w, width - padding - half_w)
      labels_safe_center_y = np.clip(y, padding + half_h, height - padding - half_h)
      svg_elements.append(f'<text x="{labels_safe_center_x:.1f}" y="{labels_safe_center_y:.1f}" font-family="sans-serif" font-size="{target_px}px" 'f'fill="gray" text-anchor="middle" dominant-baseline="central">{text}</text>')
    svg_elements.append('</svg>')    
    try:
      with open(svg_filepath, 'w', encoding='utf-8') as f:
        f.write("\n".join(svg_elements))
      Gimp.message(f"Successfully exported SVG to: {svg_filepath}")
    except Exception as e:
      Gimp.message(f"Failed to save SVG: {str(e)}") # you need to provide a fullpath including filename 

  Gimp.message("outline3 done.")

  if paintmixer_bool:
    if colorant_characterization.strip().lower().endswith(".csv"):
      Gimp.message("You provided a .csv file. Build colorant characterization dataset. May take a long time.")
      KS_dict = generate_KS_dict(meas_path=colorant_characterization,
						   white_name=white_name,
						   black_name=black_name, 
						   save_dict=True,
						   visualize=False)
    else:
      Gimp.message("We now load the colorant dataset.")
      KS_dict = load_KS_dict(dict_path=colorant_characterization) # neeed full path, so '/home/davwi/.config/GIMP/3.0/plug-ins/outlined3/deps/paintmixer/paintmixer_data/Winsor_and_Newton_Professional_Acrylics_KS_dict_includeCB.pkl'
    Gimp.message("We now find the perfect colorant combination for the target values. This may take a few seconds. (Larger colormaps take longer)")
    df_results, results_txt = calc_results_unmix(target_hex_list=colors_hexarray, #required
                                                KS_dict=KS_dict, #required
                                                pixel_count_list=pixel_counts,#([2000000] * len(target_hex_list)), 
                                                illuminant=illuminant,
                                                reference_name=reference_name,
                                                material=material,
                                                total_pixels=float(pixels_sum),
                                                canvas_size_cm2=float(dimensions_cm2),
                                                DE00_tolerance=0.01,
                                                calc_method="JAX", #minset_MI_var
                                                scale_error_in_gram=float(scale_error_in_gram), # eval process variablility
                                                var_weight = 1,
                                                cii_weight = 0,	
                                                mi_weight = 0,
                                                K_inst = 0.7)## SPIN = 1, SPEX = 0
                                                #BFGS_filtered= True)
                                                #optimize_params=True,)
                                                #pop_size = 80,

    Gimp.message(results_txt)#print(results_txt)
  
  Gimp.message("Done.")
  return procedure.new_return_values(Gimp.PDBStatusType.SUCCESS, None)

# A GIMP plug-in requires the following functions within the required class object:
# ref: https://docs.gimp.org/3.0/en/gimp-using-python-plug-in-tutorial.html
class Outlined3 (Gimp.PlugIn):
  def do_query_procedures(self):
    return [ plug_in_proc ]

  def do_set_i18n (self, name):
      return False

  def do_create_procedure(self, name):
    procedure = None
    if name == plug_in_proc:
      procedure = Gimp.ImageProcedure.new(self, name, Gimp.PDBProcType.PLUGIN, outlined3_run, None)
      procedure.set_image_types('RGB*')
      procedure.set_sensitivity_mask (Gimp.ProcedureSensitivityMask.DRAWABLE | Gimp.ProcedureSensitivityMask.NO_DRAWABLES)
      procedure.set_menu_label("_Outlined3")
      procedure.set_attribution("davwi", "David Wittig", "2026")
      procedure.add_menu_path ("<Image>/Plugins")
      procedure.set_documentation("Outlined for GIMP3", "Create the outlines for the indexed version of an image.", None)
      procedure.add_int_argument("numcols", "NumCols", None, 1, 255, 3, GObject.ParamFlags.READWRITE)
      procedure.add_int_argument("kernel_blur_factor", "Kernel Blur Factor", None, 1, 20, 5, GObject.ParamFlags.READWRITE)
      procedure.add_string_argument("svg_filepath", "SVG Export Path", "Full path to save the SVG file (e.g., C:/temp/pbn.svg). Leave blank to skip.", "", GObject.ParamFlags.READWRITE)  
      procedure.add_string_argument("colorant_characterization", "Colorant characterization dataset path", "Full path. Leave blank to skip.", colorant_characterization_default_path, GObject.ParamFlags.READWRITE)  # Winsor_and_Newton_Professional_Acrylics_KS_dict_includeCB.pkl
      procedure.add_string_argument("illuminant", "Scene Illuminant (D50 or D65)", "D50 or D65", "D50", GObject.ParamFlags.READWRITE)   
      procedure.add_string_argument("material", "Paint Medium (Arylic or Oil)", "Arylic or Oil", "Acrylic", GObject.ParamFlags.READWRITE)  
      procedure.add_string_argument("scale_error_in_gram", "scale_error_in_gram", "scale_error_in_gram", "0.00075", GObject.ParamFlags.READWRITE)   
      procedure.add_string_argument("white_name", "white_name", "white_name", "Titanium_White", GObject.ParamFlags.READWRITE)  
      procedure.add_string_argument("black_name", "black_name", "black_name", "Ivory_Black", GObject.ParamFlags.READWRITE)  
      procedure.add_string_argument("reference_name", "reference_name", "reference_name", "reference_colors", GObject.ParamFlags.READWRITE)  
      procedure.add_double_argument("K_inst", "K_inst", "K_inst", 0.0, 1.0, 0.7, GObject.ParamFlags.READWRITE)       
      procedure.add_boolean_argument("paintmixer_bool", "Calculate recipes?", "paintmixer_bool",True, GObject.ParamFlags.READWRITE)            
    return procedure

Gimp.main(Outlined3.__gtype__, sys.argv)