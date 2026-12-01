# 无线运维项目数据目录

这里收的是可供下一轮无线网络实验使用的数据。25 个来源中，17 个已有观测表、图或实验数据，1 个有升级回归案例，4 个只有文档或报告，3 个登记了官方入口。含旧实验用过的 3 个来源。

快照日期为 2026-11-30。资料库保存 54 个来源文件，合计 1,815,277,599 字节（1.82 GB）。文件大小和校验值见 [下载清单](files.json)，各来源的字段、许可和适用范围见 [完整目录](catalog.json)。

## 先用这三组

- **纽约住宅 CPE**。Buffalo 有 365,345 条按小时采集的设备记录。服务基站 ID 可以把同一小时的终端归到一起。先预测下一个小时这个组的信号质量，再与沿用上一小时读数的简单方法比较。Elmira 的 58,091 行还提供作者定义的停机比例。 [原始来源](https://github.com/WN4SS/CBRSdata/tree/665e233457e0c6faddf3d49752d83e8f632cdc92)
- **商用基站负载**。斯洛伐克现网每 15 分钟记录在线用户数、活跃用户、资源利用率和数据量。把同一扇区一天中的相同时段放在一起比较，可以研究繁忙时段的表现。一个数据点代表整个扇区。 [原始来源](https://doi.org/10.5281/zenodo.17815388)
- **带故障标签的无线网络**。SpotLight 的正常、前传网络异常和无线侧异常样本已下载。按整次实验留出，用 anomaly 标签评价模型有没有找对异常时段；故障类型来自实验场景。 [原始来源](https://github.com/netsys-edinburgh/SpotLight/tree/28ce5c39c8c308ac6d4ccdf55a0ae39725068520)

## 生成第一张可用的表

Buffalo 的每行代表一个设备在一个小时内的上报。原文件有 33 个设备序列号；作者报告 32 个安装地点，这两个数字统计对象不同。分组时去掉 7,910 行缺少服务基站 ID 的记录，保留了 54,003 行「上报小时 × 服务基站 ID」。reporting_cpes 只计算该小时有记录的设备。信号强度和信噪比按组取中位数，沿用来源时钟，没有为缺失小时补零。

纽约数据采用 CC BY-NC 4.0，派生的小时表沿用此许可并署名 WN4SS / Dash、Caezza、Malandra 等。商业使用需另行核对授权。

在本目录用 Python 3.11 及以上版本和 curl 运行。首次也可以只下载一个来源。

```sh
python3 fetch.py ny-cbrs --dest data
python3 prepare_buffalo.py data/ny-cbrs/kpi/kpi_data_buffalo.zip buffalo_hourly.csv
```

用 `python3 fetch.py sk-ran spotlight --dest data` 可取另外两组。使用 `all` 按 2026-11-30 清单取回已收集文件；仅登记入口的条目会显示提示。三个 ARA 条目只下载作者公开的 README。下载器对照快照核验 SHA-256；IODA 动态请求时间每次变化，因此额外核验实际信号序列。上游修改的文件会报告差异，已有文件会被保留。

## 基站、终端与负载

| 来源 | 本次取到的内容 | 数据粒度与用途 |
| --- | --- | --- |
| [纽约住宅固定 CPE](https://github.com/WN4SS/CBRSdata/tree/665e233457e0c6faddf3d49752d83e8f632cdc92) · `ny-cbrs` | 主要数据已下载 | 两套私人 LTE / CBRS 部署的设备级小时记录和配套天气。Buffalo 365,345 行，含服务基站 ID、设备运行时长、信号强度和质量。Elmira 58,091 行，含停机和覆盖比例。 |
| [斯洛伐克商用基站 PM 计数器](https://doi.org/10.5281/zenodo.17815388) · `sk-ran` | 主要数据已下载 | 三个原始 ZIP 内有 10 个技术/频段 CSV。每 15 分钟记录一次，包含基站、扇区、在线或活跃用户数、上下行数据量、资源占用和部分信道质量字段。 |
| [爱荷华 ARA 农村 5G 实测](https://ieee-dataport.org/documents/ara-rural-cots-5g-nr-ue-measurement-dataset) · `araue` | 仅文档或报告已下载 | 作者说明列出 7,144 条定位与小区记录。3,128 条同时有实测上下行吞吐，其余 4,016 条缺测速。 |
| [爱荷华 ARA 四站信号覆盖](https://ieee-dataport.org/documents/ara-cots-5g-nr-spatio-temporal-rsrp-measurement-dataset) · `ararsrp` | 仅文档或报告已下载 | 爱荷华州四个商用设备基站覆盖区的现场 RSRP 和地形高程；本地有作者数据说明。 |
| [维也纳、格拉茨、罗马社区网拓扑](https://doi.org/10.5281/zenodo.1218746) · `eu-mesh` | 主要数据已下载 | 完整快照包，含 Freifunk Wien、Freifunk Graz、ninux Rome 的历时图与链路记录。 |
| [美国三家运营商跨州驾测](https://github.com/NUWiNS/pam2025-multi-carrier-dataset/tree/782b712599f3710f7d3acff57097af6ca14660ae) · `us-drives` | 部分原始数据已下载 | 固定 Git 提交。已取路线 2 第一天 AT&T、T-Mobile 和 Verizon 的 RTT 对齐数据，含时间、位置、无线小区/频点、吞吐及延迟字段。 |
| [美国商用 5G 手机实验](https://networking.umn.edu/5gophers) · `5gophers` | 主要数据已下载 | 作者 v1.0 发布包，14 个 CSV 和实验说明，涵盖吞吐、遮挡、移动和切换场景。 |
| [ColO-RAN 拓扑吞吐基准](https://github.com/wineslab/colosseum-oran-coloran-dataset/tree/bd86629d07d5fbfb778ebe3afd9d0b05e5191c6b) · `coloran` | 部分原始数据已下载 | 旧实验数据。这次资料库含第 5 轮一个基站的 6 份终端 CSV；完整 v1 实验的 940 份原始无线文件可用已有 run.py 获取。 |

## 告警、升级与断线

| 来源 | 本次取到的内容 | 数据粒度与用途 |
| --- | --- | --- |
| [SpotLight 已标注故障](https://github.com/netsys-edinburgh/SpotLight/tree/28ce5c39c8c308ac6d4ccdf55a0ae39725068520) · `spotlight` | 部分原始数据已下载 | 微软剑桥室内企业级 5G 平台。已取正常 1 UE 时段、网络与无线受控异常样本，每类含平台和无线计数器；异常 CSV 有 timestamp 和 anomaly 标签。 |
| [RIPE Atlas 探针连接与断线](https://atlas.ripe.net/docs/tools-and-code/probe-connectivity/) · `ripe` | 部分原始数据已下载 | 已取 2024-09-27 UTC 一小时的 551 个连接/断开事件和同日探针元数据；按探针 ID 匹配有 46 个美国事件。 |
| [Georgia Tech IODA 美国宏观中断信号](https://api.ioda.inetintel.cc.gatech.edu/v2/docs) · `ioda` | 部分原始数据已下载 | 2024-09-27 UTC 一天的美国 BGP、主动探测与网络望远镜信号，共三条国家级序列。 |
| [NIST 受控配置变化](https://catalog.data.gov/dataset/radio-access-network-anomalous-state-detection-dataset) · `nist` | 部分原始数据已下载 | 已从 Tranche A 取得已处理的实验表、变量字典及配置打开/关闭时各一份 UE 吞吐时序，标注来自实验设计。 |
| [OpenWrt 公开升级回归案例](https://github.com/openwrt/openwrt/issues/17611) · `openwrt` | 案例记录已下载 | 4 个上游性能问题单，保留报告时间、硬件/版本描述及报告者的前后对照。#17611 描述升级后吞吐下降，回退版本后恢复。 |
| [RANalyzer 版本测试](https://github.com/wineslab/RANalyzer-Dataset/tree/32253c890fd05761c7fa205428c2571554f8bd6c) · `ranalyzer` | 主要数据已下载 | 完整处理表，8,611 次室内空口测试，65 个提交，含版本、目标负载及实际吞吐。 |
| [GuifiSants 网关事故](https://doi.org/10.7910/DVN/NKTFZM) · `guifisants` | 主要数据已下载 | 巴塞罗那社区网监控与路由拓扑。两份原始数据和论文记载的一次现场网关故障。 |

## 共享链路与天气

| 来源 | 本次取到的内容 | 数据粒度与用途 |
| --- | --- | --- |
| [爱荷华 AraHaul 农村回传链路](https://ieee-dataport.org/documents/arahaul-outdoor-wireless-backhaul-link-performance-weather-measurements) · `arahaul` | 仅文档或报告已下载 | 作者公开说明记录一条约 6.51 英里的户外回传链路，含无线链路表现与天气。 |
| [瑞典 OpenMRG 商用微波回传](https://doi.org/10.5281/zenodo.7107689) · `openmrg` | 主要数据已下载 | 作者发布的完整 ZIP，含 364 条双向商用微波链路的收发功率、链路几何、雷达与雨量计。微波数据约每 10 秒记录一次。 |
| [荷兰四年商用微波链路](https://doi.org/10.4121/be252844-b672-471e-8d69-27269a862ec1.v1) · `nl-cml` | 已核实来源入口 | 4TU 发布的多年月度/长期商用微波监测数据，包括链路元数据、原始信号和转换脚本。 |

## 美国用户体验与项目覆盖

| 来源 | 本次取到的内容 | 数据粒度与用途 |
| --- | --- | --- |
| [美国社区公共机构的长期测速](https://doi.org/10.5281/zenodo.22733300) · `us-anchors` | 主要数据已下载 | 1,980,286 次 Ookla 测试，227 个匿名站点。194 个农村站点有 1,707,691 条记录。含上下行、延迟、UTC 时间和城乡标签。 |
| [犹他州 BEAD 已提交项目表](https://connecting.utah.gov/grants/big/final-proposal/) · `utah-bead` | 主要数据已下载 | 州政府发布的 Exhibit B 项目快照，37 个项目，其中 13 条描述含 wireless 字样，含申请资金与项目说明。 |
| [M-Lab 网络组织和地区测速](https://www.measurementlab.net/kb/monthly-stats-dataset/) · `mlab` | 部分原始数据已下载 | 2024-09 的上下行两份国家/一级行政区/ASN 月度 Parquet，含样本数、吞吐分位数及下行表中的延迟和丢包统计。 |
| [Ookla 固定宽带季度网格](https://github.com/teamookla/ookla-open-data) · `ookla` | 部分原始数据已下载 | 2024 年第三季度全球固定宽带瓦片 Parquet，按地理瓦片提供上下行、延迟、设备和测试量。 |
| [Preseem 固定无线 ISP 行业报告](https://preseem.com/wp-content/uploads/2020/10/Preseem-Fixed-Wireless-Network-Report-2020-Q3-Fall-Edition.pdf) · `preseem` | 仅文档或报告已下载 | 2020 Q3 作者发布的行业 PDF，汇总接入点、用户与运营商观测。 |
| [芝加哥大学 FLOTO 长期宽带探针](https://floto.cs.uchicago.edu/data/) · `floto` | 已核实来源入口 | 设备级测速、末段延迟、ping、DNS 等结构化表，官方公布表结构。 |
| [FCC 固定宽带可用性数据](https://broadbandmap.fcc.gov/data-download/nationwide-data) · `fcc-bdc` | 已核实来源入口 | 全国申报数据入口，可按技术、提供商和地区选取公开数据。 |

## 真实升级的证据缺口

尚未找到同一商用固定无线网络同时公开真实升级批次、升级/对照终端、升级后性能和已复核原因的数据。OpenWrt 4 个报告可用来练习调查流程。原始问题单缺少正常升级分母。不同网络请分别评分。

25 项是本次检索覆盖的来源。后续新增数据可记录在新的快照中，保留原实验的冻结切分。
