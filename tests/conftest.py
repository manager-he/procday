# Global fixtures (app settings, base config)
# No import Required, fixtures can directly be used in other tests

from procday.logging.logging import setup_applevel_logger

logging_path = '.log/test.log'
setup_applevel_logger(logger_name="procday-test", file_name=logging_path)
