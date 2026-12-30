from .ashby import Ashby
from .base import ConnectorError
from .custom import Custom
from .greenhouse import Greenhouse
from .lever import Lever

CONNECTORS = {"greenhouse": Greenhouse, "lever": Lever, "ashby": Ashby, "custom": Custom}

def get_connector(ats):
    if ats not in CONNECTORS:
        raise ConnectorError(f"{ats} is not supported yet")
    return CONNECTORS[ats]()
