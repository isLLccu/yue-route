"""回归测试。运行命令 python -m unittest -v"""
from collections import Counter
from urllib.request import urlopen, Request
from urllib.error import HTTPError
from xml.etree import ElementTree as ET
import json
import threading
import unittest

from app import Handler, ThreadingHTTPServer, ask
from demo import CASES, DURATION, frame
from experiment import samples
from linker import parse, clean, edit, rank
from router import plan, search, STOPS, SERVICES, NET, bounds


class StationTests(unittest.TestCase):
    def test_normalise(self):
        self.assertEqual(parse("唔該，我喺 HKU 想去铜锣湾點搭？"), ("hku", "銅鑼灣"))
        self.assertEqual(parse("从香港大学到彩虹怎么去？"), ("香港大學", "彩虹"))
        self.assertEqual(parse("喺金鐘點去旺角？"), ("金鐘", "旺角"))
        self.assertEqual(rank("hku")[0][0], "香港大學")
        self.assertEqual(edit("九龍堂", "九龍塘"), 1)

    def test_ambiguous(self):
        x = ask({"query": "由九龍堂去旺角點搭？"})
        self.assertEqual(x["status"], "clarify")
        self.assertNotIn("route", x)
        self.assertEqual({c["name"] for c in x["link"]["from"]["candidates"]}, {"九龍","九龍塘","九龍灣"})

    def test_recheck(self):
        x = ask({"query":"我喺灣柴想去尖沙嘴"})
        self.assertEqual(x["route"]["start"], "柴灣")
        self.assertEqual(x["route"]["target"], "尖沙咀")
        self.assertEqual(x["link"]["from"]["initial"],"灣仔")
        self.assertEqual(ask({"query":"由柴灣去灣仔"})["route"]["start"],"柴灣")

    def test_normalized_repair(self):
        self.assertEqual(ask({"query":"由台炮山去大水坑"})["route"]["start"],"炮台山")
        self.assertEqual(ask({"query":"由石硤尾去炮台台山"})["route"]["target"],"炮台山")

    def test_names(self):
        for a in STOPS:
            self.assertEqual(rank(clean(a))[0][0], a)
            self.assertEqual(ask({"query":a+"到"+a})["route"]["cost"], 0)

    def test_rejection(self):
        for q in ("", "去", "由旺角去", "旺角去油塘去荃湾", "？"):
            with self.assertRaises(ValueError):
                ask({"query":q})
        self.assertEqual(ask({"query":"機場到上水"})["status"], "clarify")

    def test_partition(self):
        rows = list(samples())
        self.assertEqual(Counter(r["split"] for r in rows), {"train":540,"dev":240,"test":360})
        groups = [{r["group"] for r in rows if r["split"] == s} for s in ("train","dev","test")]
        self.assertEqual(len(set.union(*groups)), sum(map(len,groups)))
        for r in rows:
            valid = groups[["train","dev","test"].index(r["split"])]
            self.assertTrue(set([r["start"],r["end"]]) <= valid | {""})


class NetworkTests(unittest.TestCase):
    def test_shape(self):
        self.assertEqual((len(STOPS),len(SERVICES),len(NET)), (95,11,133))
        for u, edges in NET.items():
            for v, b, t, k in edges:
                self.assertIn((u,b,t,k),NET[v])

    def test_branches(self):
        self.assertEqual(plan("寶琳","康城")["changes"], 1)
        self.assertEqual(plan("羅湖","落馬洲")["changes"], 1)
        self.assertEqual(plan("大學","火炭")["rides"], 1)

    def test_walk(self):
        self.assertEqual(plan("中環","香港")["walks"],1)
        self.assertEqual(plan("尖東","尖沙咀")["cost"],5)

    def test_preference(self):
        self.assertEqual(plan("油塘","何文田",3)["rides"],10)
        self.assertEqual(plan("油塘","何文田",8)["changes"],0)

    def test_closed(self):
        self.assertIsNone(search("欣澳","迪士尼",closed="欣澳"))
        self.assertIsNone(plan("中環","迪士尼",closed="欣澳"))
        case=plan("九龍塘","旺角",3,"太子")
        self.assertEqual(case["cost"],11)
        self.assertNotIn("太子",str(case["segments"]))

    def test_consistency(self):
        for dest in STOPS:
            hs,hl = bounds(dest)
            for u,edges in NET.items():
                for v,b,c,_ in edges:
                    self.assertLessEqual(hs[u[0]], b + hs[v[0]])
                    self.assertLessEqual(hl[u[1]], c + hl[v[1]])

    def test_demo(self):
        for n in range(len(CASES)):
            for t in (0, 3, 6):
                xml = frame(ask, n*DURATION+t)
                self.assertIn("svg",ET.fromstring(xml).tag)


class EndpointTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server=ThreadingHTTPServer(("127.0.0.1",0),Handler)
        threading.Thread(target=cls.server.serve_forever,daemon=True).start()
        cls.url="http://127.0.0.1:%d" % cls.server.server_port

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def test_pages(self):
        for path in ("/","/style.css","/app.js","/api/stations","/api/results","/demo","/api/demo?time=6"):
            with urlopen(self.url+path,timeout=5) as response:
                self.assertEqual(response.status,200)
                self.assertGreater(len(response.read()),100)

    def test_api(self):
        req=Request(self.url+"/api/ask",data=json.dumps({"query":"喺香港大學去彩虹點搭？"}).encode(),
                    headers={"Content-Type":"application/json"})
        with urlopen(req,timeout=5) as f:
            self.assertEqual(json.load(f)["route"]["cost"],18)
        with self.assertRaises(HTTPError) as e:
            urlopen(self.url+"/api/ask",data=b"{}")
        self.assertEqual(e.exception.code,400)


if __name__=="__main__":
    unittest.main()
