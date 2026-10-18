"""Recreate a 1e-6 Ah rounded NASA-derived capacity table from a cited public CSV.

Upstream: https://github.com/amirhossein-sadeghi2003/battery-health-forecasting-baselines/blob/main/data/processed/discharge_capacity.csv
Git blob SHA: adc395fdf25c6fa1b911535dc0ffc1c2a10e589e
The embedded values below are base-36 encoded measured capacities (in micro-Ah),
NOT simulated measurements. Only a subset of original columns is retained.
For full raw traces, fetch the original NASA MATLAB files as documented in README.
"""
from pathlib import Path
import csv

PACKED = {
'B0005': '''13sh3.13kmv.13c5x.13c3j.13bme.13cem.13c0a.134rh.13406.133vp.133vw.12vui.12vi0.12v9c.12mw6.12mij.12mvo.12n98.12n16.13l6a.13lh5.13csx.134s5.1349m.134mm.12vpr.12wa9.12vo1.12n0u.12o19.13ouz.138kw.1308w.12s2k.12og2.12kep.12byz.127pn.1202y.12032.11w3k.11rt7.11vwh.11s30.11jn6.11c0q.117kr.12fyw.127x1.11vpg.11nq2.11fw7.11bx1.117tz.1101e.10rxb.10nut.10kda.10fyv.10bjo.1042v.zw16.zw3t.znqc.zk3q.zg4e.z7ha.z3s2.yztr.yvzd.yrn1.yjb2.yfmr.ybqi.y34x.xzlp.xyy7.y746.xr2i.xjhi.xfiu.xfay.xblt.x74a.wywt.wqy2.wrf1.wmvr.wiwe.yf23.xio9.x6ik.wue0.wq7d.wihp.wel6.wah0.w6ll.vycc.vui4.vqam.vma2.vuj4.w2e4.vqld.vi2i.v5u5.v60y.v6pc.v236.uu33.uq1x.uq0k.ulwh.uhxk.udp1.u9tl.u9yb.u63y.uq0g.utrj.udmz.u5mu.u16c.txp9.ttit.tpmd.tl5h.th50.tdht.tdhp.t91c.th9c.tpj4.tcze.t92n.t102.t18y.t1ao.sx4z.st6l.sp67.sp43.slbr.sh6s.scyr.s93t.s9c2.s979.sdi8.t5h6.spl7.shhh.sdcq.s9gq.s5hf.s59u.s13o.rxfd.rxod.rxpu.rtgf.rtlm.rq1k.rltv.rlel.s21j.sefr''',
'B0006': '''17mh6.17elw.175hq.175gl.16vm8.175xn.175bh.1674m.166na.15y7j.15p8f.15gv3.1580g.14z82.14qvf.14hpr.149ae.1410y.1411h.16fhn.15yge.15pef.158ra.15pj1.14r4w.149le.141le.13s48.13jrk.13t1p.15960.14cc8.13rjh.13f6b.12z70.12vad.12ini.1268d.11yit.11qdz.11ij7.11a79.11lx1.11ulv.115st.10q0e.10hl4.1336v.12r5s.1226p.11e91.1129j.10lzh.10dvf.101vz.ztpx.zlg7.ze0h.z5jb.yx3k.yhea.ydac.y9rv.y10r.xxfg.xl7m.xgqp.x8w3.x0si.woxu.wsod.wofl.wgmt.wcnk.w8hp.w0eo.vvv4.wss0.w8jw.vwqf.vona.vosc.vkqn.vgcc.v431.v4b8.v0mk.v0ee.uwei.y5mb.x57a.wgr6.w4mb.vsdj.vkjq.vco8.v48s.v0er.uw6c.uobv.ukbt.ug20.ug7x.v4kg.uoli.ubu0.u7r7.u41h.twik.tw12.ts05.tnry.tfxt.tjqm.tg00.tbr6.t7xi.t3wx.t06t.to0x.u47v.tjtr.tbre.t3b7.szl9.svo2.snn4.sj6r.sf3e.sbqj.sbgp.s75t.sb7r.svop.sf5p.s2w7.rz40.rvee.rv9o.rmzn.rf2t.rf1k.rb1x.rb4f.r34k.qys9.qv0s.quzz.qr13.qv5n.rn7x.r2yc.qqy0.qepk.qaui.q6p8.pyhr.pu9c.pqm6.piny.pehn.pa8n.p6bn.oqai.oygh.ou4t.p6m7.pevf''',
'B0007': '''14j58.14b3x.14b4n.14b7n.14a6z.14b5o.14akf.14bs5.142nv.142xw.142xo.13ux0.13ugz.13uf4.13uoy.13u7k.13ls9.13mbx.13m7v.14b7x.14br4.14bgn.143oh.14320.143f4.13uvw.13v7m.13ujh.13m18.13muq.14dak.13xd1.13p2t.13l46.13db0.13dka.139bs.1317f.12xmi.12to6.12tue.12pk7.12v2s.12pq0.12ho7.129zx.125pj.12wis.12x07.12l2r.12dio.125pz.121up.11xxz.11q35.11i1c.11i1e.11eh1.11abi.111ro.10y64.10qij.10qia.10ijo.10itq.10aro.1067e.102o2.zyp3.zv1y.zqlp.zmm2.zivk.zf3v.zb01.z2ny.z2jj.z6an.yyxe.yqxp.yn8r.yms0.ynh0.yiya.yb2s.y7f1.y7ne.y7bz.y3cr.1073p.yumi.ympr.yexr.y6ov.y362.xz9k.xv46.xrg3.xn9i.xnm9.xjr6.xff6.xjjq.xr9f.xjs1.xfij.x7wq.x39h.x457.x3te.wvvp.wrlk.wrq6.wrus.wnuq.wjt8.wfxs.wfwl.wg63.wvm0.wzlt.wnmx.wfvx.wbex.w7vg.w3q6.vzw1.vzjy.vvqz.vrxj.vs4j.vnmz.vrfy.w3yx.vrku.vnr0.vjv1.vjzs.vfyb.vbwn.v7zr.v3vf.v42o.v0dc.v0bp.uw6c.us7q.usnj.us93.uwjm.vg3q.v49k.v0ma.uwhr.uonj.uosg.uki8.ukdk.ugnj.ucuf.ud1e.u8m0.u8qb.u50b.u54w.u0lj.uh23.upaf''',
'B0018': '''13rbx.13i7w.13fg2.138k2.13a4c.136wh.1318x.12wle.12o7e.132po.12u8t.12oic.12dto.1284v.1266j.11yo9.11wom.11l3y.11fe4.118sh.1141p.10mcz.10oku.10lim.11hpy.1150i.10wvr.10ova.10f5w.10b4l.101rj.zxyp.zp4j.zip4.zbs0.z4he.yvwh.yrnu.yldj.zx90.zclx.yzjz.yn8g.yizb.y72g.110c3.10sif.10ci8.zyky.zldf.zpt7.zape.yug4.yjy6.yezt.zve5.z5rn.yksx.y4gw.y089.xv71.xix9.xcbm.x0fh.wu81.wtt3.wml0.wafz.w6i6.w2ld.wv76.wnt1.w6bs.vzk2.vsjg.vqjm.vkys.vgqb.v92k.v16i.v4z1.ux2g.uujr.umco.ujgn.vi44.v4ti.uxaq.um54.uc67.v6cx.um3i.ufg7.uc95.u4mo.u6ri.txtj.tva7.ts1g.tjph.tolh.tdcl.tfoi.tbil.t2ui.vavj.v2wk.utod.um4w.ubnn.uayp.tzf9.twn8.tske.tpgr.tr5j.thvb.t90t.t4ll.surb.ukyj.u580.tv83.tr6h.td8s.tkkv.tc2b.t7ht.t80d.sz3t.t1d9.sqrf''',
}

def main():
    path = Path(__file__).resolve().parents[1] / 'data/processed/nasa_capacity.csv'
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('w', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        writer.writerow(['battery_id', 'discharge_index', 'capacity_ah', 'source', 'measurement_context'])
        for cell_id, packed in PACKED.items():
            for i, value in enumerate(packed.split('.'), start=1):
                writer.writerow([cell_id, i, f'{int(value, 36) / 1_000_000:.6f}', 'NASA_PCoE_secondary_extraction', 'lab_18650_cell'])
    print('Wrote', path, '| observations:', sum(len(p.split('.')) for p in PACKED.values()))

if __name__ == '__main__':
    main()
