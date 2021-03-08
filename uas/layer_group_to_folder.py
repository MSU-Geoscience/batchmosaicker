from qgis.core import QgsProject, QgsLayerTreeGroup
import os
import shutil
def run(output_path):
    """Run method that actually sorts layers"""

    root = QgsProject.instance().layerTreeRoot()

    for listCh in root.children():

        if isinstance(listCh, QgsLayerTreeGroup):
            group_name = listCh.name()
            group_names = group_name.split('_')

            group_path = os.path.join(output_path, group_names[0])
            if not os.path.isdir(group_path):
                os.mkdir(group_path)
            if len(group_names > 1):
                sub_group = os.path.join(group_path, group_names[1])

                if not os.path.isdir(sub_group):
                    os.mkdir(sub_group)
            else:
                sub_group = group_path

            layers_list = listCh.findLayers()

            for q in layers_list:
                source = q.layer().source()
                file_name = os.path.basename(source)
                output_file = os.path.join(sub_group, file_name)
                shutil.copyfile(source, output_file)

run('/media/geodev/Data2/cloudshadow/test1')