import math

def floor(x):
    return math.floor(x)

def mod(x, y):
    return x - y * floor(x / y)

def cpr_nl(lat):
    """
    NL function for CPR.
    """
    if abs(lat) >= 87.0:
        return 1
    
    numerator = 1 - math.cos(math.pi / (2 * 15))
    denominator = 1 - math.cos(2 * math.pi / 360 * abs(lat))
    
    try:
        val = math.sqrt(numerator / denominator)
        nl = floor(2 * math.pi * 
                   math.acos(1 - (1 - math.cos(math.pi / (2 * 15))) / 
                             (math.cos(math.pi / 180 * abs(lat)) ** 2)))
        # NaN protection
        if math.isnan(nl): return 1
        return int(nl)
    except:
        return 59

def decode_cpr(lat0, lon0, lat1, lon1, recent_lat=None, recent_lon=None):
    """
    Decode airborne position using Global CPR (Odd and Even frames).
    lat0, lon0: Even frame encoded CPR values (0-131071)
    lat1, lon1: Odd frame encoded CPR values (0-131071)
    """
    # Normalize encoded values to 0-1 range
    lat0_norm = lat0 / 131072.0
    lon0_norm = lon0 / 131072.0
    lat1_norm = lat1 / 131072.0
    lon1_norm = lon1 / 131072.0
    
    # 1. Lat
    j = floor(59 * lat0_norm - 60 * lat1_norm + 0.5)
    
    d_lat_0 = 360.0 / 60.0
    d_lat_1 = 360.0 / 59.0
    
    lat_even = d_lat_0 * (mod(j, 60) + lat0_norm)
    lat_odd = d_lat_1 * (mod(j, 59) + lat1_norm)
    
    if lat_even >= 270: lat_even -= 360
    if lat_odd >= 270: lat_odd -= 360
    
    # Check hemisphere validation using recent position or just pick one if consistent?
    # Usually we verify the index 'j' solution. 
    # For simplified implementation, we use the computed lat_even.
    
    # NL check
    nl_even = cpr_nl(lat_even)
    nl_odd = cpr_nl(lat_odd)
    
    if nl_even != nl_odd:
        # Zones don't match for this latitude
        return None, None 

    # 2. Lon
    nl = nl_even
    if nl > 0:
        d_lon = 360.0 / nl
    else:
        d_lon = 360.0
        
    m = floor(lon0_norm * (nl - 1) - lon1_norm * nl + 0.5)
    
    n0 = max(nl, 1) # N(L0)
    n1 = max(nl - 1, 1) # N(L1)
    
    d_lon_0 = 360.0 / n0
    d_lon_1 = 360.0 / n1
    
    lon_even = d_lon_0 * (mod(m, n0) + lon0_norm)
    lon_odd = d_lon_1 * (mod(m, n1) + lon1_norm)
    
    if lon_even >= 180: lon_even -= 360
    if lon_odd >= 180: lon_odd -= 360
    
    # Return Even frame solution as primary
    # Typically use the frame that is most recent.
    # We will return the even solution for now.
    
    return lat_even, lon_even
