# 粤路 YueRoute

一个可在本机运行的港铁文字问路系统。输入粤语、普通话或中英混写的起终点，系统先检索站名，再决定直接给出路线还是询问用户。项目保留了实验原始结果及演示播放页。

## 运行

需要 Python 3.10 或更高版本及现代浏览器。程序只用 Python 标准库，无须安装模型、下载数据或配置 API 密钥。

- Windows 解压后双击 `run_windows.bat`，或在项目目录执行 `py -3 app.py --open`。
- macOS 或 Linux 在项目目录执行 `python3 app.py --open`。
- 也可以执行 `python app.py --port 8765`，访问 [本地查询页](http://127.0.0.1:8765/) 或 [49 秒演示](http://127.0.0.1:8765/demo)。请保持终端窗口开启，按 Ctrl+C 结束。
- 如果端口被占用，改用 `python app.py --open --port 8888`。不要直接在资源管理器中打开 HTML 文件，页面需要本地接口。

## 可直接试用的问句

| 输入 | 检查点 |
| --- | --- |
| 喺香港大學去彩虹點搭？ | 均衡模式下经金钟、九龙塘，共 12 站、2 次换接，代价为 18。 |
| 由油塘去何文田要轉幾次車？ | 均衡时经钻石山换乘，少换乘时沿观塘线直达。 |
| 我喺灣柴想去尖沙嘴 | 字序复核将“灣柴”还原为“柴灣”，终点近似匹配“尖沙咀”。 |
| 由九龍堂去旺角點搭？ | 请求确认起点，选“九龍塘”后再模拟关闭太子站。 |
| 由寶琳去康城點搭？ | 将军澳线的不同支路间须换车。 |
| 由中環去迪士尼 | 模拟封闭欣澳后路径不可达。 |

## 复现实验

在项目根目录按顺序执行。Windows 也可双击 `reproduce_windows.bat`。各脚本会更新本地结果副本，若要保留原计时记录请先复制 results 目录。

```sh
python experiment.py
python validate.py
python stress.py
python -m unittest -v
```

1. `experiment.py` 以 20261216 为主随机种子，在 45、20、30 个互不重叠的站名组上生成训练、验证和测试问句。全站名词典属于检索库，只有训练组标签参与拟合。使用验证组选择阈值，并在五次分组上比较。三种权重均枚举 95 × 94 个有向站对，核对优先队列结果与 Floyd–Warshall 最优代价。
2. `validate.py` 对照首轮逻辑回归与增加字序、重字复核后的输出。复核规则根据初测结果设计，同批回测只作诊断。另拟的 36 条功能用例不是真实乘客调查。
3. `stress.py` 固定模型，另外生成 300 条双端扰动问句。对太子、欣澳分别删点核验，并对相同的 1000 个站对重复计时 7 轮。微秒数随进程负载、硬件和解释器版本变化。
4. `test_project.py` 检查 HTTP 接口、解析、候选、字序修正、图一致性、分支、跨站步行、断路和演示帧。启动服务后如更换模型文件，重启服务即可载入。

## 结构和记录

| 文件 | 用途 |
| --- | --- |
| app.py、web/ | 本地 HTTP 接口、查询与实验页面 |
| linker.py、data/model.json | 编辑距离检索、首选候选打分、阈值判断及结构复核 |
| router.py、data/network.json | 站点与列车服务的联合状态、A*、Dijkstra、封站重搜 |
| demo.py | 内置演示视图，逐帧调用与查询页相同的 ask 函数 |
| data/stations.tsv | 繁体站名、简体站名、英文名与少量别名，无表头 |
| data/checks.tsv | 功能用例，短横线表示不属于图内站名 |
| results/queries.csv、curve.csv、repeated.csv | 初选逐问结果、阈值曲线与五组划分 |
| results/routes.csv、summary.json | 全站对代价、出队数、模型与汇总指标 |
| results/checks.csv、review.csv、validation.json | 另拟用例、复核回测及汇总 |
| results/stress.csv、stress.json、timing.csv | 双端扰动、删点实验及耗时 |

## 模型边界

代价等于乘车区间数加两倍跨站步行次数，再加换接权重乘换接次数。换接包括同站换车和模型内的跨站步行。权重可取 0、3、8。显示的模型分数估计初选站名是否可靠，无概率保证。系统只解析约定的双端点句式，无法可靠解释地标、途经点、多意图或开放问答。模板数据有意提高了错字比例，不用于估算真实乘客的误答率。

网络是根据公开资料手工整理的教学快照，覆盖 9 条线路。东铁线按经火炭的常规服务建模，将军澳线和东铁线各拆为两条支路服务。只连接中环与香港、尖沙咀与尖东两组跨站步行。机场快线、马场站、轻铁、实际时刻、临时班次、票务和其他步行选择未建模。模型中的封站是删除节点的假设实验。请以运营方行程指南为准。

## 资料来源

- 香港铁路有限公司 [港铁路线图及车站目录](https://www.mtr.com.hk/ch/customer/services/system_map.html) 和 [铁路网络](https://www.mtr.com.hk/ch/corporate/operations/detail_network.html)。
- 香港政府开放数据平台 [港铁线及车站数据说明](https://data.gov.hk/sc-data/dataset/mtr-data-routes-fares-barrier-free-facilities/resource/871375b8-1013-40dd-94a3-1c9febdf6a4a)。项目自行编码了站序和别名，并未打包官方地图或整份原始文件。
- Hart、Nilsson、Raphael 的 [A* 论文](https://doi.org/10.1109/TSSC.1968.300136)，Dijkstra 的 [最短路论文](https://doi.org/10.1007/BF01386390)，Geifman 与 El-Yaniv 的 [选择性分类研究](https://proceedings.neurips.cc/paper/2017/hash/4a8423d5e91fda00bb7e46540e2b0cf1-Abstract.html)。

