from subprocess import call
moz_path = '/media/geodev/Data2/MBRACE_HSI/2019-07/AUG_01_19/100099_WMS68_Flight4_B_2019_08_01_17_28_12_reversed.tif'
tiffs = ['/media/geodev/Data2/MBRACE_HSI/2019-07/AUG_01_19/100094_WMS66_Flight6_2019_08_01_15_23_12/Flight6_2_FL3_rf',
        '/media/geodev/Data2/MBRACE_HSI/2019-07/AUG_01_19/100094_WMS66_Flight6_2019_08_01_15_23_12/Flight6_2_FL2_rf',
        '/media/geodev/Data2/MBRACE_HSI/2019-07/AUG_01_19/100094_WMS66_Flight6_2019_08_01_15_23_12/Flight6_2_FL1_rf']
tiffs_str = '" "'.join(tiffs)
cmd = 'gdal_merge.py -n 0 -a_nodata 0 -ot Float32 -o "{}" -of GTiff "{}" '.format(
    moz_path, tiffs_str
)
call(cmd, shell=True)