from uas_utils import prepare_files_from_layer, prepare_output, mosaic_files

output_tifs = prepare_files_from_layer()

for idx, tiffs in output_tifs.items():
    output_path, name = prepare_output(output_tifs, idx)

    mosaic_files(tiffs, output_path, name, idx)
