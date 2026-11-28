"""Portable calendar features for the original Charging tree model.

Values are the binary64 results of the original scalar NumPy formula
sin/cos(2*pi*i/period), evaluated with NumPy 2.3.5 on Linux. They depend
only on calendar position, not on any observation, target or test label.
Keeping the original bits avoids platform libm differences at tree splits.
"""
_MONTH_HEX=(
    ("0x0.0p+0","0x1.0000000000000p+0"),
    ("0x1.fffffffffffffp-2","0x1.bb67ae8584cabp-1"),
    ("0x1.bb67ae8584caap-1","0x1.0000000000001p-1"),
    ("0x1.0000000000000p+0","0x1.1a62633145c07p-54"),
    ("0x1.bb67ae8584cabp-1","-0x1.ffffffffffffcp-2"),
    ("0x1.fffffffffffffp-2","-0x1.bb67ae8584cabp-1"),
    ("0x1.1a62633145c07p-53","-0x1.0000000000000p+0"),
    ("-0x1.ffffffffffffbp-2","-0x1.bb67ae8584cacp-1"),
    ("-0x1.bb67ae8584ca8p-1","-0x1.0000000000004p-1"),
    ("-0x1.0000000000000p+0","-0x1.a79394c9e8a0ap-53"),
    ("-0x1.bb67ae8584caap-1","0x1.0000000000001p-1"),
    ("-0x1.0000000000004p-1","0x1.bb67ae8584ca8p-1"),
)
_WEEK_HEX=(
    ("0x0.0p+0","0x1.0000000000000p+0"),
    ("0x1.904c37505de4bp-1","0x1.3f3a0e28bedd2p-1"),
    ("0x1.f329c0558e969p-1","-0x1.c7b90e3024580p-3"),
    ("0x1.bc4c04d71abc3p-2","-0x1.cd4bca9cb5c70p-1"),
    ("-0x1.bc4c04d71abbfp-2","-0x1.cd4bca9cb5c71p-1"),
    ("-0x1.f329c0558e969p-1","-0x1.c7b90e3024589p-3"),
    ("-0x1.904c37505de4cp-1","0x1.3f3a0e28bedd0p-1"),
)
MONTH=tuple(tuple(float.fromhex(x) for x in pair) for pair in _MONTH_HEX)
WEEK=tuple(tuple(float.fromhex(x) for x in pair) for pair in _WEEK_HEX)

def calendar_features(t):
    ms,mc=MONTH[t.month-1]
    ws,wc=WEEK[t.weekday()]
    return dict(month_sin=ms,month_cos=mc,weekday_sin=ws,weekday_cos=wc)

def portable_runtime(base,post_id,bundle):
    """Preserve original runtime state and model; canonicalize four features."""
    class PortableCalendarRuntime(base):
        def _features_at(self,t,row):
            features=super()._features_at(t,row)
            features.update(calendar_features(t))
            return features
    return PortableCalendarRuntime(post_id,bundle)
