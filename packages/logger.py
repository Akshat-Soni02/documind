import logging
import logging.handlers
import sys
import os
import coloredlogs

def logger_setup(log_name='documind_app', log_level=logging.INFO, log_file='app.log'):
    """
    Sets up a logger.

    This logger will output to both the console and a rotating file. It includes
    detailed formatting to provide context for log messages.

    Args:
        log_name (str): The name of the logger.
        log_level (int): The minimum logging level to capture (e.g., logging.INFO).
        log_file (str): The path to the log file.

    Returns:
        logging.Logger: A configured logger instance.
    """
    # Create a logger instance
    logger = logging.getLogger(log_name)
    logger.setLevel(log_level)

    # Prevent logs from being propagated to the root logger
    logger.propagate = False

    # Example: 2025-09-30 18:30:00,123 - my_app - INFO - [main.py:my_function:50] - This is a log message.
    log_format = logging.Formatter(
        '%(asctime)s - %(name)s - %(levelname)s - [%(pathname)s:%(funcName)s:%(lineno)d] - %(message)s'
    )

    # # --- Handler 1: Console (StreamHandler) ---
    # # Logs to standard output, useful for containerized environments (Docker, Kubernetes)
    # # where logs are collected from stdout.
    # console_handler = logging.StreamHandler(sys.stdout)
    # console_handler.setFormatter(log_format)
    # console_handler.setLevel(log_level)

    # --- Handler 1: Colored Console (coloredlogs) ---
    # Installs a colored log handler to the logger instance.
    coloredlogs.install(level=log_level, logger=logger, fmt='%(asctime)s - %(name)s - %(levelname)s - [%(pathname)s:%(funcName)s:%(lineno)d] - %(message)s')

    # --- Handler 2: Rotating File (RotatingFileHandler) ---
    # Logs to a file, rotating it when it reaches a certain size to prevent
    # log files from growing indefinitely.
    # maxBytes=10MB, backupCount=5 means it will keep 5 old log files of 10MB each.
    log_dir = os.path.dirname(log_file)
    if log_dir and not os.path.exists(log_dir):
        os.makedirs(log_dir)

    file_handler = logging.handlers.RotatingFileHandler(
        log_file, maxBytes=10*1024*1024, backupCount=5
    )
    file_handler.setFormatter(log_format)
    file_handler.setLevel(log_level)

    if not logger.handlers:
        logger.addHandler(file_handler)

    return logger