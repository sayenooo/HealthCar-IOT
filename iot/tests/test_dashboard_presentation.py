import unittest
import pandas as pd
from iot.dashboard import fmt,default_channel,point_chart

class DashboardPresentationTests(unittest.TestCase):
    def test_units_and_default_channel(self):
        self.assertEqual(fmt(.098119,"probability"),"9.81%")
        self.assertEqual(fmt(17.858,"degC"),"17.858 °C")
        self.assertEqual(fmt(None,"probability"),"Unavailable")
        self.assertEqual(default_channel("igbt",["capture_index","vce_on_median"]),1)
        self.assertEqual(default_channel("pronostia",["force_n","horizontal_centered_rms"]),1)
        self.assertEqual(default_channel("unknown",["other"]),0)

    def test_probability_chart_scale_and_nulls(self):
        frame=pd.DataFrame({"sequence":[5800,5801,5802],"prediction":[.1,None,.5]}).set_index("sequence")
        chart=point_chart(frame,["prediction"],True)
        spec=chart.to_dict()
        self.assertFalse(spec["encoding"]["x"]["scale"]["zero"])
        self.assertEqual(spec["encoding"]["y"]["scale"]["domain"],[0,100])
        self.assertEqual(chart.data["plot_value"].tolist(),[10.0,50.0])
        self.assertEqual(chart.data["sequence"].tolist(),[5800,5802])

    def test_telemetry_value_column(self):
        frame=pd.DataFrame({"sequence":[1,2,3],"value":[1.5,None,2.5]}).set_index("sequence")
        chart=point_chart(frame,["value"])
        self.assertEqual(chart.data["plot_value"].tolist(),[1.5,2.5])
        self.assertEqual(chart.data["series"].tolist(),["Measurement","Measurement"])
        self.assertEqual(chart.to_dict()["encoding"]["y"]["field"],"plot_value")
