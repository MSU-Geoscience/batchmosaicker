# -*- coding: utf-8 -*-
"""
/***************************************************************************
 Batch Mosaicker
                                 A QGIS plugin
 GUI wrapper for Batch Mosaicker
                             -------------------
        begin                : 2017-03-18
        copyright            : (C) 2017 by Wondimagegn Tesfaye Beshah
        email                : wondim81@gmail.com
 ***************************************************************************/
/***************************************************************************
 *                                                                         *
 *   This program is free software; you can redistribute it and/or modify  *
 *   it under the terms of the GNU General Public License as published by  *
 *   the Free Software Foundation; either version 3 of the License, or     *
 *   (at your option) any later version.                                   *
 *                                                                         *
 ***************************************************************************/
"""
import os, random
from glob import glob
import os.path
from qgis.PyQt.QtCore import QUrl, Qt
from qgis.PyQt.QtGui import QCursor, QStandardItem, QStandardItemModel
from qgis.PyQt.QtWidgets import (
    QApplication,
    QCheckBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QLabel,
    QPushButton,
    QMessageBox
)

from qgis.core import QgsProject

from .ui_batch_mosaicker import Ui_BatchMosaickerDialog
from ..mosaicker.process_mosaic import (
    ParamStore, ProcessMosaic, GPX_FIELDS, get_file_number, process_for_glint, create_raster_polygon, SOURCE_NODATA,DESTINATION_NODATA
)
from .. import HOME, STATIC_HELP, EN_HELP
from .help_starter import StaticHelp, STATIC_HELP_FILE

class Mosaicker(QDialog, Ui_BatchMosaickerDialog):
    """
    A GUI class that enable users set parmeters to batch import gpx files.
    """
    def __init__(self, iface):
        """
        Initializes the user interface and properties.
        :param iface: The QGis interface
        :type iface: qgis.utils.iface
        """
        QDialog.__init__(self, iface.mainWindow())
        self.iface = iface
        self.canvas = self.iface.mapCanvas()
        self.help_box_width = 206
        self.curr_help_box_width = 0  # the width of the help box before hiding
        self.setupUi(self)
        self.field_items = {}
        self.params = ParamStore(self)
        self.process = ProcessMosaic(self)
        self.init_gui()
        self.hidden = False

        self._help_anchor = ''
        self._help_text = ''

        self._data_folder_path = None
        self.excluded_fields = []
        self.connect_signals_and_events()

    def init_gui(self):
        """
        Initializes the GUI.
        """
        self.rename_buttonbox()
        self.add_dynamic_help_button()
        self.add_remove_raw_checkbox()
        self.hide_dynamic_help(on_load_hide=True)

        self.tab_widget.removeTab(2)
        self.populate_overlapping_areas()
        self.populate_resampling_method()
        self.set_default_values()

    def add_remove_raw_checkbox(self):
        """
        Adds the option to delete raw hyperspectral data once converted.
        """
        self.remove_raw_chk = QCheckBox(
            QApplication.translate('Mosaicker', 'Remove raw data after converting to GeoTIFF'),
            self.input_output_tab
        )
        self.remove_raw_chk.setToolTip(QApplication.translate(
            'Mosaicker',
            'Raw hyperspectral files are converted to GeoTIFF before mosaicking. '
            'If checked, each converted raw file and its .hdr file are permanently deleted.'
        ))
        self.gridLayout.addWidget(self.remove_raw_chk, self.gridLayout.rowCount(), 1, 1, 3)

    def connect_signals_and_events(self):
        """
        Connects signals and events.
        :return:
        :rtype:
        """
        self.buttonBox.helpRequested.connect(self.on_show_static_help)

        self.data_folder_btn.clicked.connect(
            lambda: self.file_dialog(self.data_folder_line)
        )
        self.output_folder_btn.clicked.connect(
            lambda: self.file_dialog(self.output_folder_line)
        )
        self.data_folder_line.textChanged.connect(self.validate_folder_path)
        self.mission_chk.stateChanged.connect(self.on_mission_changed)

        self.mission_map_chk.stateChanged.connect(self.on_mission_map_changed)
        self.date_map_chk.stateChanged.connect(self.on_date_map_changed)
        self.flight_map_chk.stateChanged.connect(self.on_flight_map_changed)


        self.date_chk.stateChanged.connect(self.on_date_changed)
        self.dynamic_help_btn.clicked.connect(self.on_dynamic_help)
        self.clean_up_btn.clicked.connect(self.on_clean_up)
        self.dynamic_help_box.loadFinished.connect(self.on_help_loaded)

        self.sunglint_preview_btn.clicked.connect(
            self.show_sun_glint
        )
        self.buttonBox.button(QDialogButtonBox.StandardButton.Abort).clicked.connect(self.process.on_stop_mosaicking)
        self.buttonBox.button(QDialogButtonBox.StandardButton.Cancel).clicked.connect(self.on_hide)
        self.mousePressEvent = self.set_help_text

    def show_sun_glint(self):
        self.sunglint_percent_dsb.setEnabled(False)

        self.set_input_value()
        input_tif = None
        tiffs = glob('{}/**/{}/*.tif'.format(
            self.params.data_folder,
            self.flight_folders_line.text()), recursive=True)
        print (tiffs)
        file_number = 1000
        # print (tiffs )
        while file_number:
            tif = random.choice(tiffs)
            print(tif)

            file_number = get_file_number(tif, 3)
            if file_number is None:
                continue
            file_number = int(file_number)
            if file_number > 25:
                input_tif = tif
                break

        glint_tif = process_for_glint(
            '>', input_tif, DESTINATION_NODATA
            , 'gl', params=self.params
        )
        # self.curr_sunglint_percent = value
        # boundary_shp = glint_tif.replace('.tif', '.shp')
        # output_boundary = create_raster_polygon(glint_tif, boundary_shp)
        layer2 = self.iface.addRasterLayer(input_tif, os.path.basename(input_tif))
        layer = self.iface.addRasterLayer(glint_tif, os.path.basename(glint_tif))
        # QgsProject.instance().layerTreeRoot().findLayer(layer2.id()).setItemVisibilityChecked(False)
        root = QgsProject.instance().layerTreeRoot()
        allLayers = root.layerOrder()
        for lyr in allLayers:
            if lyr == layer2:
                root.findLayer(lyr.id()).setItemVisibilityChecked(False)

        provider = layer.dataProvider()

        provider.setNoDataValue(1, 0)  # first one is referred to band number

        canvas = self.iface.mapCanvas()
        extent = layer2.extent()
        canvas.setExtent(extent)

        layer.triggerRepaint()

        # self.iface.addVectorLayer(boundary_shp, os.path.basename(boundary_shp), "ogr")
        print ('glint_tif: ', glint_tif)

        self.sunglint_percent_dsb.setEnabled(True)

    def on_show_static_help(self):
        static_help = StaticHelp(self)

        help_path = os.path.join(STATIC_HELP, STATIC_HELP_FILE)

        if not os.path.isfile(help_path) and not os.path.isdir(STATIC_HELP):
            help_path = os.path.join(EN_HELP, STATIC_HELP_FILE)

        url = QUrl.fromLocalFile(help_path)
        static_help.help_view.load(url)
        static_help.show()

    def on_mission_map_changed(self):
        if self.mission_map_chk.isChecked():
            self.mission_chk.setChecked(True)

    def on_date_map_changed(self):
        if self.date_map_chk.isChecked():
            self.date_chk.setChecked(True)

    def on_flight_map_changed(self):
        if self.flight_map_chk.isChecked():
            self.flight_chk.setChecked(True)
        else:
            self.flight_map_chk.setChecked(False)

    def on_mission_changed(self):
        if self.mission_chk.isChecked():
            self.date_chk.setChecked(True)
        else:
            self.mission_map_chk.setChecked(False)

    def on_date_changed(self):
        if self.date_chk.isChecked():
            self.flight_chk.setChecked(True)
        else:
            self.date_map_chk.setChecked(False)

    def set_help_text(self, event):
        """
        Help event listener that responds to mouse click on labels to show
        dynamic help text.
        :param event: The event
        :type event: QMouseEvent
        """
        if not self.dynamic_help_box.isVisible():
            return
        widget = QApplication.widgetAt(QCursor.pos())
        if isinstance(widget, QLabel):
            text = widget.text()
            self.load_html_from_text(text)

    def load_html_from_text(self, text):
        """
        Loads html file by constructing the path using a clicked label.
        :param text: The label text
        :type text: String
        """
        self.dynamic_help_box.setHtml('')
        anchor_text = text.replace(' ', '_').lower().replace('-', '_')
        file_name = 'help'
        help_path = '{}/{}.html'.format(STATIC_HELP, file_name)

        if not os.path.isfile(help_path) and not os.path.isdir(STATIC_HELP):
            help_path = '{}/{}.html'.format(EN_HELP, file_name)
        help_url = QUrl()
        help_url.setPath(help_path)
        self._help_anchor = anchor_text
        self._help_text = text

        self.dynamic_help_box.load(help_url)

    def on_help_loaded(self, ok):
        """
        A slot raised when an HTML loading finishes.
        :param ok: The success or failure of the load status.
        True if successful.
        :type ok: Boolean
        """
        if ok:
            if self._help_anchor == '':
                return

            script = (
                "var el = document.getElementById('{0}') || "
                "document.getElementsByName('{0}')[0]; "
                "if (el) el.scrollIntoView();"
            ).format(self._help_anchor)
            self.dynamic_help_box.page().runJavaScript(script)

    def add_dynamic_help_button(self):
        """
        Adds the dynamic help button.
        """
        self.dynamic_help_btn = QPushButton(
            QApplication.translate(
                'Mosaicker', 'Show Dynamic Help'
            )
        )
        self.buttonBox.addButton(
            self.dynamic_help_btn, QDialogButtonBox.ButtonRole.ActionRole
        )

    def hide_dynamic_help(self, on_load_hide=False):
        """
        Hides the dynamic help button.
        :param on_load_hide: Determins weather the method is called when the
        GUI is loaded or not.
        :type on_load_hide: Boolean
        """
        if not on_load_hide:
            self.curr_help_box_width = self.dynamic_help_box.width()

        self.dynamic_help_box.setVisible(False)
        self.resize(self.width() - self.curr_help_box_width, self.height())

        self.resize(self.width() - 30, self.height())
        hide_text = QApplication.translate(
            'Mosaicker', 'Show Dynamic Help'
        )
        self.dynamic_help_btn.setText(hide_text)

    def show_dynamic_help(self):
        """
        Shows the dynamic help box.
        """
        self.dynamic_help_box.setVisible(True)

        if self.curr_help_box_width > 0:
            self.resize(self.width() + self.curr_help_box_width, self.height())
            self.dynamic_help_box.resize(
                self.curr_help_box_width, self.dynamic_help_box.height()
            )
        else:

            self.resize(self.width() + self.help_box_width, self.height())

            self.dynamic_help_box.resize(
                self.help_box_width, self.dynamic_help_box.height()
            )
            first_info = QApplication.translate(
                'Mosaicker', 'To read the description of each input here, '
                               'click on any input label on the left side. '
            )
            self.dynamic_help_box.setHtml(first_info)
        hide_text = QApplication.translate(
            'Mosaicker', 'Hide Dynamic Help'
        )
        self.dynamic_help_btn.setText(hide_text)

    def on_dynamic_help(self):
        """
        A slot raised when the show/hide dynamic help button is clicked.
        """
        if self.dynamic_help_box.isVisible():
            self.hide_dynamic_help()
        else:
            self.show_dynamic_help()

    def on_clean_up(self):
        """
        Cleans up intermediate GeoTIFF and saga files.
        :return:
        :rtype:
        """
        log_name = QApplication.translate(
            'Mosaicker',
            'Log'
        )
        self.tab_widget.insertTab(3, self.log_tab, log_name)

        if self._data_folder_path is None:
            self.progress_text_edit.append('No data folder is specified to clean up.')
            return
        if len(self._data_folder_path) < 2:
            self.progress_text_edit.append('No data folder is specified to clean up.')
            return

        self.progress_text_edit.append('Started cleaning up')
        delete_files = []
        for dir_path, sub_dirs, files in os.walk(self._data_folder_path):
            for a_file in files:
                file_p = os.path.join(dir_path, a_file)
                if a_file.endswith(('.sdat', '.sgrd', '.sdat.aux.xml', '.mgrd')):

                    delete_files.append(file_p)
              
        self.progress_text_edit.append('Found {} files to delete'.format(len(delete_files)))
        for f in delete_files:
            os.remove(f)
        self.progress_text_edit.append('Removed all the files!')

    def rename_buttonbox(self):
        """
        Rename the Ok and Cancel buttons to Import and Exit.
        :return:
        :rtype:
        """
        import_txt = QApplication.translate(
            'Mosaicker', 'Run'
        )
        exit_txt = QApplication.translate(
            'Mosaicker', 'Hide'
        )
        self.buttonBox.button(QDialogButtonBox.StandardButton.Ok).setText(import_txt)
        self.buttonBox.button(QDialogButtonBox.StandardButton.Cancel).setText(exit_txt)

    def on_update_progress(self, text):
        """
        A slot raised to update the progress by emitting progress message.
        :param text: The progress message.
        :type text: String
        """
        QApplication.processEvents()
        self.progress_text_edit.append(text)

    def on_prevent_collapse(self):
        """
        Prevent the extent box collapse when the checkbox is clicked.
        """
        self.extent_box.setCollapsed(False)

    def set_default_values(self):
        self.curr_sunglint_percent = 5.0
        self.sunglint_percent_dsb.setValue(5.0)
        self.flight_folders_line.setText('clip')
        self.resample_cbo.setCurrentIndex(0)
        self.overlap_cbo.setCurrentIndex(0)
        self.blend_dist_dsb.setValue(1.0)
        self.overlap_fit_none_rad.setChecked(True)
        self.cell_size_dsb.setValue(0.111078)


    def populate_resampling_method(self):
        """
        Populate the resampling methods combobox.
        """
        # self.resample_cbo.addItem('', None)
        for key, value in self.params.resampling_methods.items():
            self.resample_cbo.addItem(value, key)

    def populate_overlapping_areas(self):
        """
        Populate the resampling methods combobox.
        """
        # self.overlap_cbo.addItem('', None)
        for key, value in self.params.overlapping_areas.items():
            self.overlap_cbo.addItem(value, key)

    def populate_field_box(self):
        """
        Populate the fields combobox.
        """
        model = QStandardItemModel(1, 0)
        model.setColumnCount(2)
        field_count = len(GPX_FIELDS)
        half_count = int(field_count/2)
        for i, item_text in enumerate(GPX_FIELDS.values()):
            item = QStandardItem(item_text)
            item.setCheckState(Qt.CheckState.Checked)
            item.setCheckable(True)
            if i >= half_count:
                model.setItem(i-half_count, 1, item)
                self.field_items[item_text] = 1
            else:
                model.setItem(i, 0, item)
                self.field_items[item_text] = 0
        self.exclude_fields_view.setModel(model)
        self.exclude_fields_view.model().itemChanged.connect(
            self.on_fields_toggled
        )

    def on_fields_group_box_toggled(self):
        """
        A slot raised when the fields group box is checked or unchecked.
        Removes the selection from all fields when unchecked and selects all
        fields when checked.
        """
        for text, column in self.field_items.items():
            items = self.exclude_fields_view.model().findItems(
                text, Qt.MatchFlag.MatchExactly, column
            )
            for item in items:
                if self.exclude_fields_groupbox.isChecked():
                    item.setCheckState(Qt.CheckState.Checked)
                else:
                    item.setCheckState(Qt.CheckState.Unchecked)

    def on_fields_toggled(self, item):
        """
        A slot raised when a field is checked or unchecked.
        The field unchecked is added to excluded_fields list. If checked,
        the field will be removed from the excluded_list.
        :param item: The field item
        :type item: QStandardItem
        """
        if item.checkState() == Qt.CheckState.Unchecked:
            self.excluded_fields.append(item.text())
        else:
            self.excluded_fields.remove(item.text())

    def file_dialog(self, line_edit):
        """
        Displays a file dialog for a user to specify a GPX Folder.
        :param line_edit: The line edit in which the folder is going to be set.
        :type line_edit: QLineEdit
        """
        title = QApplication.translate(
            "Mosaicker",
            "Select a Folder"
        )
        last_path = HOME
        path = QFileDialog.getExistingDirectory(
            self.iface.mainWindow(),
            title,
            last_path,
            QFileDialog.Option.ShowDirsOnly
        )
        if len(path) > 0:
            line_edit.setText(path)

        if line_edit == self.data_folder_line:
            self._data_folder_path = path

    def validate_folder_path(self, text):
        """
        Checks the folder path corresponds to a real folder.
        :param text: The path
        :type text: String
        :return: None
        :rtype: NoneType
        """
        if text == '':
            return
        if not os.path.isdir(text):
            title = QApplication.translate('Mosaicker', 'Invalid Path')
            message = QApplication.translate(
                'Mosaicker', 'The folder is not valid.'
            )
            QMessageBox.critical(
                self, title, message
            )
            # if invalid, set the earlier accepted path
            if self.sender() == self.input_gpx_folder:
                self.sender().setText(self._data_folder_path)

    def set_input_value(self):
        """
        Sets the input values to the ParamStore properties.
        """
        self.params.data_folder = self.data_folder_line.text()
        self.params.output_folder = self.output_folder_line.text()
        self.params.mission = self.mission_chk.isChecked()
        self.params.date = self.date_chk.isChecked()
        self.params.flight = self.flight_chk.isChecked()

        self.params.flight_map = self.flight_map_chk.isChecked()
        self.params.date_map = self.date_map_chk.isChecked()
        self.params.mission_map = self.mission_map_chk.isChecked()

        # self.params.cleanup_internal_files = self.clean_up_interm_files_chk.isChecked()
        # self.params.not_cleanup_internal_files = self.dont_cleanup_interm_chk.isChecked()
        self.params.flight_folders = self.flight_folders_line.text()
        self.params.sunglint_percent = self.sunglint_percent_dsb.value()
        self.params.overlapping_areas_fit_none = self.overlap_fit_none_rad.isChecked()
        self.params.blend_dist = self.blend_dist_dsb.value()
        self.params.cell_size = self.cell_size_dsb.value()
        self.params.cell_size_from_input = self.cell_size_from_input_chk.isChecked()
        self.params.overwrite = self.overwrite_chk.isChecked()
        self.params.overwrite_order = self.overwrite_order_chk.isChecked()
        self.params.remove_raw = self.remove_raw_chk.isChecked()
        self.params.resampling_method = self.resample_cbo.itemData(
            self.resample_cbo.currentIndex()
        )
        self.params.overlapping_area_val = self.overlap_cbo.itemData(
            self.overlap_cbo.currentIndex()
        )
        if self.overlap_fit_none_rad.isChecked():
            self.params.fit = '0'
        else:
            self.params.fit = '1'

        self.params.iface = self.iface
        self.params.set_required()

    def validate_mandatory_inputs(self):
        """
        Validates mandatory inputs are filled.
        :return: Return true if valid and false if not valid.
        :rtype:
        """
        unfilled = []
        for input_name, input_var in self.params.required.items():
            if input_var == '' or input_var is None:
                unfilled.append(input_name)
            elif isinstance(input_var, list) and len(input_var) < 1:
                unfilled.append(input_name)

        if len(unfilled) > 0:
            title = QApplication.translate(
                'Mosaicker', 'Mandatory Field Error')
            message = QApplication.translate(
                'Mosaicker', 'The following mandatory fields are empty:'
                               '\n{}'.format('\n'.join(unfilled))
            )
            QMessageBox.critical(
                self, title, message
            )
            return False
        return True

    def accept(self):
        """
        A builtin slot raised when the dialog is accepted with the click of
        the Import button. It starts the import process.
        :return: None if mandatory inputs are not filled.
        :rtype: NoneType
        """
        self.hidden = False
        self.process.stopped = False
        self.set_input_value()
        if not self.validate_mandatory_inputs():
            return
        log_name = QApplication.translate(
            'Mosaicker',
            'Log'
        )
        self.tab_widget.insertTab(3, self.log_tab, log_name)
        self.progress_text_edit.clear()

        text_1 = QApplication.translate(
            'Mosaicker',
            '<html><b>Started mosaicking all files in '
        )
        text_2 = QApplication.translate('Mosaicker', '</b></html>')

        start_text = '{} {}{}'.format(
            text_1, self.params.data_folder, text_2
        )

        self.progress_text_edit.append(start_text)
        self.tab_widget.setCurrentIndex(3)
        self.tab_widget.setCurrentWidget(self.log_tab)


        # self.process.progress.connect(self.on_update_progress)
        self.process.run(self.params)

    def on_hide(self):
        self.hidden = True
        self.reject()

    def reject(self):

        if self.process.stopped:
            pass

        if self.hidden:
            self.hide()

