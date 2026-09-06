"""
Logging utility for hyperspectral mosaicking
"""
import os
import logging
from datetime import datetime


def setup_logger(log_folder=None):
    """
    Setup logger for mosaicking operations
    :param log_folder: Folder to save logs (default: plugin folder)
    :return: Logger instance
    """
    if log_folder is None:
        # Default to plugin folder
        plugin_dir = os.path.dirname(os.path.dirname(__file__))
        log_folder = os.path.join(plugin_dir, 'logs')
    
    # Create log folder if it doesn't exist
    os.makedirs(log_folder, exist_ok=True)
    
    # Create logger
    logger = logging.getLogger('hyperspectral_mosaic')
    logger.setLevel(logging.DEBUG)
    
    # Clear existing handlers
    logger.handlers = []
    
    # Create file handler with timestamp
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    log_file = os.path.join(log_folder, f'mosaic_{timestamp}.log')
    file_handler = logging.FileHandler(log_file)
    file_handler.setLevel(logging.DEBUG)
    
    # Create console handler
    console_handler = logging.StreamHandler()
    console_handler.setLevel(logging.INFO)
    
    # Create formatter
    formatter = logging.Formatter(
        '%(asctime)s - %(name)s - %(levelname)s - [%(filename)s:%(lineno)d] - %(message)s'
    )
    file_handler.setFormatter(formatter)
    console_handler.setFormatter(formatter)
    
    # Add handlers
    logger.addHandler(file_handler)
    logger.addHandler(console_handler)
    
    logger.info(f"Logger initialized. Log file: {log_file}")
    
    return logger, log_file


def get_logger():
    """
    Get existing logger or create new one
    :return: Logger instance
    """
    logger = logging.getLogger('hyperspectral_mosaic')
    if not logger.handlers:
        logger, _ = setup_logger()
    return logger
