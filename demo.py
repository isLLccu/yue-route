"""运行演示。每一幕调用与问路界面相同的查询函数，依据返回值绘制矢量视图。"""
from html import escape
from router import STOPS, LINES

CASES = [
    ("粤语问路", "喺香港大學去彩虹點搭？", 3, None,
     "识别起终点后，沿站序逐段显示乘车方向，并比较三种搜索方法。"),
    ("比较路线", "由油塘去何文田要轉幾次車？", 3, None,
     "均衡模式下，系统选择在钻石山换车，少坐四站。"),
    ("调整偏好", "由油塘去何文田要轉幾次車？", 8, None,
     "把换接权重调到 8，同一问句改为沿观塘线直达。"),
    ("错字复核", "我喺灣柴想去尖沙嘴", 3, None,
     "相邻字调换后能唯一匹配柴湾，终点“尖沙嘴”按近似站名识别。"),
    ("请求确认", "由九龍堂去旺角點搭？", 3, None,
     "三个候选相似度相同。先确认“九龙塘”，避免直接给出错误路线。"),
    ("确认站名", "由九龍塘去旺角點搭？", 3, None,
     "确认起点为九龙塘后，沿观塘线乘坐三站即可到达旺角。"),
    ("模拟封站", "由九龍塘去旺角點搭？", 3, "太子",
     "模拟太子站不可通过，系统重新搜索，改经金钟换乘荃湾线。"),
]
DURATION = 7
DARK, MUTED, TEAL, BG, WHITE, LIGHT = "#142f33", "#536e70", "#066554", "#f1f6f4", "#fff", "#e4f3ec"


def frame(ask, time):
    index = min(len(CASES)-1, max(0, int(time//DURATION)))
    t = min(DURATION, max(0, time - DURATION*index))
    title, q, weight, closed, caption = CASES[index]
    data = ask(dict(query=q, penalty=weight, closed=closed))
    svg = ['<svg xmlns="http://www.w3.org/2000/svg" width="1600" height="900" viewBox="0 0 1600 900">',
           '<g font-family="Noto Sans CJK SC, Microsoft YaHei, sans-serif">']
    add = svg.append

    def rect(x,y,w,h,c=WHITE,r=14,b="none"):
        add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{c}" stroke="{b}"/>')

    def txt(x,y,value,size=24,c=DARK,weight=400,anchor="start"):
        add(f'<text x="{x}" y="{y}" text-anchor="{anchor}" font-size="{size}" fill="{c}" font-weight="{weight}">{escape(str(value))}</text>')

    def circle(x,y,r,c,stroke="none",width=0):
        add(f'<circle cx="{x}" cy="{y}" r="{r}" fill="{c}" stroke="{stroke}" stroke-width="{width}"/>')

    def line(x1,y1,x2,y2,c,w):
        add(f'<path d="M{x1} {y1}L{x2} {y2}" fill="none" stroke="{c}" stroke-width="{w}" stroke-linecap="round"/>')

    rect(0,0,1600,900,BG,0)
    rect(0,0,1600,96,WHITE,0)
    rect(56,21,55,55,TEAL,15)
    for x,y in ((70,36),(97,36),(83.5,63)):
        line(83.5,49,x,y,WHITE,5)
        circle(x,y,4.7,"#baee9d")
    txt(128,60,"粤路",34,DARK,700)
    txt(217,59,"YueRoute",28,TEAL,700)
    txt(408,59,"港铁路径检索",25,MUTED)
    circle(1201,50,6,"#25835e")
    txt(1221,58,f"静态路网　{len(LINES)} 条线路　{len(STOPS)} 座车站",22,MUTED)
    rect(56,124,1488,94,WHITE,16,"#aecdc3")
    circle(102,167,13,WHITE,TEAL,3.5)
    line(111,177,122,188,TEAL,4)
    n = min(len(q),int((t+0.12)*len(q)/1.05)) if index not in (0,2,6) else len(q)
    txt(149,183,q[:n]+("▏" if n<len(q) else ""),34,DARK,500)
    for j,(key,label) in enumerate([(0,"少走站"),(3,"均衡"),(8,"少换乘")]):
        x=1094+j*147
        rect(x,141,133,60,TEAL if key==weight else BG,11)
        txt(x+66.5,179,label,22,WHITE if key==weight else MUTED,600,"middle")
    rect(56,244,1012,519)
    rect(1092,244,452,519)
    if t<1.05 and index not in (0,2,6):
        txt(98,325,"解析问句",29,TEAL,700)
        txt(98,389,"匹配站名与候选项",25,MUTED)
        rect(98,424,911,10,BG,5)
        rect(98,424,911*min(t/1.05,1),10,TEAL,5)
        txt(1130,325,"等待站名确认",26,MUTED)
    else:
        z = data["link"]
        txt(1128,303,"站名识别",26,DARK,700)
        txt(1507,301,'阈值 %.2f'%z['threshold'],20,MUTED,400,"end")
        for i,k in enumerate(("from","to")):
            a=z[k]
            y=364+i*58
            rect(1128,y-31,43,42,BG,9)
            txt(1149,y,"起终"[i],21,TEAL,600,"middle")
            txt(1191,y,a["name"] if a["accepted"] else a["token"],24,DARK,600)
            txt(1507,y,"字序复核" if a.get("repair") else f'{100*a["confidence"]:.1f}%',22,TEAL,600,"end")
        line(1128,464,1507,464,"#dce7e4",2)
        if data["status"]=="clarify":
            txt(96,314,"请确认起点「九龍堂」",37,DARK,700)
            txt(96,364,"有多个相近站名，暂停生成路线。",23,MUTED)
            for i,a in enumerate(z["from"]["candidates"]):
                y=396+i*111
                chosen=i==1 and t>5.0
                rect(94,y,933,91,LIGHT if chosen else BG,13,TEAL if chosen else "none")
                txt(126,y+55,a["name"],28,DARK,700)
                txt(470,y+55,'相似度 %.1f%%'%(a["score"]*100),22,MUTED)
                txt(979,y+55,"选用这个车站" if chosen else "待确认",22,TEAL,600,"end")
            txt(1128,519,"暂不搜索",26,DARK,700)
            txt(1128,580,"候选分数并列，模型首选分数",22,MUTED)
            txt(1128,618,"低于阈值。确认起点后再查询。",22,MUTED)
        else:
            r=data["route"]
            txt(96,313,r["start"]+'  →  '+r["target"],37,DARK,700)
            rect(795,269,230,59,"#fff1da" if closed else LIGHT,10)
            txt(910,307,"模拟封站　"+closed if closed else "换接权重　"+str(weight),23,"#965319" if closed else TEAL,600,"middle")
            txt(96,366,f'{r["rides"]} 站　 /　 {r["changes"]} 次换接　 /　 总代价 {r["cost"]}',24,MUTED)
            stops,colors,chg=[],[],set()
            for seg in r["segments"]:
                if stops:
                    chg.add(len(stops)-1)
                else:
                    stops.append(seg["stations"][0])
                for s in seg["stations"][1:]:
                    stops.append(s)
                    colors.append(seg["color"])
            rect(92,396,938,151,"#f6faf8",13)
            right=len(stops)-1
            pos=lambda i:151+821*i/right
            for i,c in enumerate(colors):
                line(pos(i),470,pos(i+1),470,c,10)
            for i,name in enumerate(stops):
                big = i in chg or i in (0,right)
                color=DARK if i in chg else colors[min(i,right-1)]
                circle(pos(i),470,13 if big else 8,WHITE,color,5 if big else 3)
                if big:
                    circle(pos(i),470,5,color)
                txt(pos(i),516 if i%2==0 else 441,name,21 if big else 19,DARK if big else MUTED,700 if big else 500,"middle")
            progress=max(0,min(1,(t-1.2)/3.3))
            if 0<progress<1:
                x=pos(progress*right)
                circle(x,470,15,TEAL,WHITE,4)
                circle(x,470,6,WHITE)
            for i,seg in enumerate(r["segments"]):
                y=600+i*60
                rect(97,y-24,8,33,seg["color"],4)
                txt(123,y,seg["name"],24,seg["color"],700)
                txt(314,y,seg["stations"][0]+'  →  '+seg["stations"][-1],24,DARK,600)
                txt(1019,y,f'往 {seg["toward"]}　·　{len(seg["stations"])-1} 站',21,MUTED,400,"end")
            txt(1128,520,"有效出队数",26,DARK,700)
            e=r["expanded"]
            for i,(m,s,c) in enumerate([("dijkstra","Dijkstra","#a6bbb7"),("station","A* 站点下界","#73978f"),("dual","A* 双下界",TEAL)]):
                y=576+i*68
                txt(1128,y,s,21,DARK,500)
                txt(1506,y,e[m],23,DARK,700,"end")
                rect(1128,y+15,378,10,BG,5)
                rect(1128,y+15,378*e[m]/max(e.values())*max(.02,min(1,(t-1)/.7)),10,c,5)
    rect(0,790,1600,110,"#123735",0)
    txt(59,858,f'{index+1:02d} / {len(CASES):02d}',23,"#a1d6c2",600)
    txt(201,858,title,26,"#c8f5a9",700)
    txt(383,858,caption,26,WHITE,500)
    rect(0,790,1600*(index+t/DURATION)/len(CASES),6,"#8bd6a8",0)
    add("</g></svg>")
    return "".join(svg)


def player():
    return """<!doctype html><html lang="zh-CN"><meta charset="utf-8">
    <title>粤路 · 运行演示</title>
    <style>body{margin:0;background:#112d2c;color:white;text-align:center;font:16px sans-serif}
    img{display:block;margin:auto;max-width:100%;height:min(90vh,56.25vw)}
    button,a{margin:12px;border:0;border-radius:8px;padding:10px 20px;font-size:16px;background:#daF2d7;color:#15453d;text-decoration:none;cursor:pointer}</style>
    <img id="stage" alt="系统运行演示"><button id="pause">暂停</button><button id="restart">重新播放</button><a href="/">返回查询</a>
    <script>let t=0,playing=true,last=performance.now(),end=""" + str(len(CASES)*DURATION) + """;
    const stage=document.getElementById('stage'),button=document.getElementById('pause');
    button.onclick=()=>{playing=!playing;button.textContent=playing?'暂停':'继续';if(t>=end)t=0};
    document.getElementById('restart').onclick=()=>{t=0;playing=true;button.textContent='暂停'};
    setInterval(()=>{let now=performance.now();if(playing&&stage.complete){t=Math.min(end,t+(now-last)/1000);stage.src='/api/demo?time='+t.toFixed(2);
    if(t>=end){playing=false;button.textContent='再看一次'}}last=now},100);</script></html>"""
