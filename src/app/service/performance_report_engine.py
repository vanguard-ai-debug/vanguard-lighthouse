import json
from typing import Dict, List, Any, Optional
from collections import defaultdict


class LighthouseAnalyzer:
    """
    异步工具类：从已加载的 Lighthouse JSON 数据中提取性能指标
    输入：直接传入解析后的 dict
    """

    # 资源分类关键词
    I18N_KEYWORDS = ["i18n", "locale", "lang", "zh-", "en-", "ja-", "ko-", "fr-", "de-"]

    def __init__(self, data: Dict):
        """
        :param data: 已解析的 Lighthouse JSON 数据（dict）
        """
        self.data = data

    def _classify_resource(self, req: Dict) -> str:
        """根据 URL 和 resourceType 分类资源"""
        url = req.get("url", "").lower()

        # 国际化资源
        if any(kw in url for kw in self.I18N_KEYWORDS):
            return "i18n"

        # 文件扩展名判断
        if any(url.endswith(ext) for ext in [".js", ".mjs", ".js.map"]):
            return "JavaScript"
        if any(url.endswith(ext) for ext in [".css", ".css.map"]):
            return "CSS"
        if any(url.endswith(ext) for ext in [".png", ".jpg", ".jpeg", ".gif", ".webp", ".avif", ".svg", ".ico"]):
            return "Picture"
        if any(url.endswith(ext) for ext in [".html", ".htm"]):
            return "HTML"
        if any(url.endswith(ext) for ext in [".woff", ".woff2", ".ttf", ".eot", ".otf"]):
            return "Font"

        # fallback: resourceType
        resource_type = req.get("resourceType", "").lower()
        if "script" in resource_type:
            return "JavaScript"
        if "stylesheet" in resource_type:
            return "CSS"
        if "image" in resource_type:
            return "Picture"
        if "font" in resource_type:
            return "Font"
        if "document" in resource_type:
            return "HTML"

        return "Other"

    def _calculate_fps_from_trace(self, trace_events: List[Dict]) -> Optional[float]:
        """从 trace 中计算 FPS（同步）"""
        frame_events = []
        FRAME_EVENTS = {"FrameStart", "DrawFrame", "ActivateLayerTree"}

        for event in trace_events:
            cat = event.get("cat", "")
            name = event.get("name", "")
            if "devtools.timeline" in cat and name in FRAME_EVENTS:
                ts = event.get("ts")
                if ts:
                    frame_events.append(ts / 1000.0)  # 微秒 → 毫秒

        if len(frame_events) < 2:
            return None

        frame_events = sorted(set(frame_events))
        intervals = [frame_events[i] - frame_events[i-1] for i in range(1, len(frame_events))]
        valid_intervals = [t for t in intervals if 0 < t < 1000]

        if not valid_intervals:
            return None

        avg_interval = sum(valid_intervals) / len(valid_intervals)
        return round(1000 / avg_interval, 2)

    def _analyze_resource_loading(self, audits: Dict) -> Dict[str, Dict]:
        """分析资源加载时间（同步）"""
        if "network-requests" not in audits:
            return {}

        requests = audits.get("network-requests", {}).get("details", {}).get("items", [])
        resource_stats = defaultdict(list)

        for req in requests:
            # 保护性检查：确保存在 URL
            url = req.get("url")
            if not url:
                continue

            # 兼容不同字段：优先使用 networkRequestTime/networkEndTime，回退到 startTime/endTime，再回退到 requestStart/responseEnd
            start = (
                req.get("networkRequestTime")
                if req.get("networkRequestTime") is not None else
                (req.get("startTime") if req.get("startTime") is not None else req.get("requestStart", 0))
            )
            end = (
                req.get("networkEndTime")
                if req.get("networkEndTime") is not None else
                (req.get("endTime") if req.get("endTime") is not None else req.get("responseEnd", 0))
            )

            # 计算耗时（networkRequestTime/networkEndTime 已经是毫秒单位）
            try:
                load_time_ms = float(end) - float(start)
            except Exception:
                load_time_ms = 0

            # 跳过无效或非正值
            if load_time_ms is None or load_time_ms <= 0:
                continue

            category = self._classify_resource(req)
            resource_stats[category].append({
                "url": url,
                "loadTime": round(load_time_ms),
                "transferSize": req.get("transferSize", 0)
            })

        # 聚合
        summary = {}
        for cat, items in resource_stats.items():
            times = [item["loadTime"] for item in items]
            sizes = [item["transferSize"] for item in items]
            summary[cat] = {
                "count": len(items),
                "totalLoadTime": round(sum(times)),
                "avgLoadTime": round(sum(times) / len(times)),
                "maxLoadTime": round(max(times)),
                "totalTransferSize": sum(sizes)
            }
        return summary

    def _analyze_api_requests(self, audits: Dict) -> Dict[str, Any]:
        """分析API接口响应时间和错误率"""
        if "network-requests" not in audits:
            return {"avgResponseTime": 0, "errorRate": 0}

        requests = audits.get("network-requests", {}).get("details", {}).get("items", [])
        
        # API前缀列表（从剪贴板中的前缀）
        API_PREFIXES = [
            "https://api.spotterio.com",
            "https://api.dev.spotterio.com", 
            "https://api.tst.spotterio.com"
        ]
        
        api_requests = []
        error_count = 0
        total_response_time = 0
        
        for req in requests:
            url = req.get("url", "")
            # 只处理指定前缀的API请求
            if any(url.startswith(prefix) for prefix in API_PREFIXES):
                status_code = req.get("statusCode", 0)
                
                # 计算响应时间
                start = req.get("networkRequestTime", 0)
                end = req.get("networkEndTime", 0)
                try:
                    response_time = float(end) - float(start)
                    if response_time > 0:
                        total_response_time += response_time
                        api_requests.append({
                            "url": url,
                            "responseTime": response_time,
                            "statusCode": status_code
                        })
                        
                        # 统计错误请求（4XX/5XX）
                        if status_code >= 400:
                            error_count += 1
                except Exception:
                    continue
        
        # 计算指标
        total_requests = len(api_requests)
        avg_response_time = round(total_response_time / total_requests) if total_requests > 0 else 0
        error_rate = round((error_count / total_requests) * 100, 2) if total_requests > 0 else 0
        
        return {
            "avgResponseTime": avg_response_time,
            "errorRate": error_rate,
            "totalRequests": total_requests,
            "errorCount": error_count
        }

    def _analyze_diagnostics(self, audits: Dict) -> Dict[str, Any]:
        """提取Lighthouse关键诊断结果，生成详实的优化建议"""
        critical_issues = []
        opportunities = []
        
        # 关键性能问题（需要立即修复的性能问题）
        critical_diagnostics = {
            # 核心Web Vitals相关
            "largest-contentful-paint": {
                "title": "减少最大内容绘制时间",
                "description": "LCP 时间过长影响用户感知的加载速度",
                "impact": "high",
                "category": "performance"
            },
            "total-blocking-time": {
                "title": "减少总阻塞时间",
                "description": "长任务阻塞主线程响应用户输入",
                "impact": "high",
                "category": "performance"
            },
            "cumulative-layout-shift": {
                "title": "减少累积布局偏移",
                "description": "布局偏移会导致用户意外点击和糟糕的用户体验",
                "impact": "high",
                "category": "performance"
            },
            "first-contentful-paint": {
                "title": "减少首次内容绘制时间",
                "description": "FCP 时间过长会让用户觉得页面响应缓慢",
                "impact": "high",
                "category": "performance"
            },
            
            # JavaScript性能问题
            "mainthread-work-breakdown": {
                "title": "缩短 JavaScript 执行时间",
                "description": "主线程工作时间过长会阻塞用户交互",
                "impact": "high",
                "category": "performance"
            },
            "bootup-time": {
                "title": "减少 JavaScript 执行时间",
                "description": "JavaScript 启动时间过长影响页面加载",
                "impact": "high", 
                "category": "performance"
            },
            "unused-javascript": {
                "title": "减少未使用的 JavaScript",
                "description": "删除未使用的代码可减少网络活动消耗",
                "impact": "medium",
                "category": "performance"
            },
            
            # 资源加载问题
            "server-response-time": {
                "title": "缩短服务器响应时间",
                "description": "服务器响应时间过长会延迟所有其他资源的加载",
                "impact": "high",
                "category": "performance"
            },
            "speed-index": {
                "title": "改善速度指数",
                "description": "速度指数衡量页面内容填充的速度",
                "impact": "high",
                "category": "performance"
            },
            
            # DOM和渲染问题
            "unsized-images": {
                "title": "避免 DOM 规模过大",
                "description": "大型 DOM 会增加内存使用量，导致样式计算用时更长",
                "impact": "medium",
                "category": "performance"
            },
            "non-composited-animations": {
                "title": "避免非合成动画",
                "description": "非合成动画会导致布局重计算和重绘",
                "impact": "medium",
                "category": "performance"
            },
            
            # 第三方代码影响
            "third-party-summary": {
                "title": "降低第三方代码的影响",
                "description": "第三方代码会显著影响加载性能",
                "impact": "medium",
                "category": "performance"
            }
        }
        
        # 处理关键问题
        for audit_id, config in critical_diagnostics.items():
            if audit_id in audits:
                audit = audits[audit_id]
                score = audit.get("score")
                numeric_value = audit.get("numericValue", 0)
                
                # 收集需要优化的关键问题
                # 对于有评分的审计：评分<0.9表示需要优化
                # 对于无评分但有数值的审计：数值>0表示存在问题
                should_include = False
                
                if score is not None:
                    should_include = score < 0.9
                elif numeric_value > 0:
                    should_include = True
                elif audit_id in ["server-response-time", "speed-index"]:
                    # 这些指标即使评分为1也可能需要关注
                    should_include = True
                
                if should_include:
                    issue = self._build_diagnostic_item(audit, config, audit_id)
                    critical_issues.append(issue)
        
        # 计算总的潜在节省时间
        total_savings = sum([
            item.get("savings", {}).get("ms", 0) 
            for item in critical_issues 
            if item.get("savings", {}).get("ms", 0) > 0
        ])
        
        return {
            "criticalIssues": critical_issues,
            "summary": {
                "criticalCount": len(critical_issues),
                "totalSavings": total_savings,
                "averageScore": round(sum([
                    item.get("score", 1) for item in critical_issues 
                    if item.get("score") is not None
                ]) / max(len([item for item in critical_issues if item.get("score") is not None]), 1), 2)
            }
        }
    
    def _build_diagnostic_item(self, audit: Dict, config: Dict, audit_id: str) -> Dict:
        """构建诊断项目的详细信息"""
        score = audit.get("score")
        display_value = audit.get("displayValue", "")
        numeric_value = audit.get("numericValue")
        numeric_unit = audit.get("numericUnit", "")
        
        # 基础项目信息
        item = {
            "id": audit_id,
            "title": config["title"],
            "description": config["description"],
            "impact": config["impact"],
            "category": config["category"],
            "score": score,
            "displayValue": display_value
        }
        
        # 添加数值信息
        if numeric_value is not None:
            item["numericValue"] = numeric_value
            item["numericUnit"] = numeric_unit
            
            # 计算潜在节省
            if numeric_unit in ["millisecond", "ms"]:
                item["savings"] = {
                    "ms": round(numeric_value),
                    "description": f"可节省 {round(numeric_value/1000, 1)} 秒" if numeric_value > 1000 else f"可节省 {round(numeric_value)} 毫秒"
                }
            elif numeric_unit in ["byte", "bytes"]:
                kb = numeric_value / 1024
                item["savings"] = {
                    "bytes": round(numeric_value),
                    "description": f"可节省 {round(kb)} KiB" if kb > 1 else f"可节省 {round(numeric_value)} 字节"
                }
        
        # 添加详细信息和建议
        details = audit.get("details")
        if details and isinstance(details, dict):
            items = details.get("items", [])
            if items:
                item["itemCount"] = len(items)
                
                # 根据不同类型提取关键信息
                if audit_id == "mainthread-work-breakdown":
                    item["breakdown"] = [
                        {
                            "category": i.get("group", "其他"),
                            "duration": round(i.get("duration", 0)),
                            "percentage": f"{round(i.get('duration', 0) / sum([x.get('duration', 0) for x in items]) * 100, 1)}%"
                        }
                        for i in items[:5]
                    ]
                    item["recommendation"] = "考虑代码拆分、延迟加载非关键 JavaScript，或使用 Web Workers 处理计算密集型任务"
                
                elif audit_id == "bootup-time":
                    item["topScripts"] = [
                        {
                            "url": i.get("url", "").split('/')[-1],  # 只显示文件名
                            "total": round(i.get("total", 0)),
                            "scripting": round(i.get("scripting", 0))
                        }
                        for i in items[:3]
                    ]
                    item["recommendation"] = "移除未使用的代码，拆分代码包，延迟加载非关键脚本"
                
                elif audit_id == "uses-rel-preconnect":
                    item["origins"] = [i.get("url", "") for i in items[:3]]
                    item["recommendation"] = f"在 <head> 中添加 <link rel=preconnect> 标签预连接到 {len(items)} 个重要第三方来源"
                
                elif audit_id == "unsized-images":
                    item["recommendation"] = f"为 {len(items)} 个图像元素设置明确的 width 和 height 属性，避免布局偏移"
                
                elif audit_id == "unused-javascript":
                    item["topScripts"] = [
                        {
                            "url": i.get("url", "").split('/')[-1],
                            "wastedBytes": round(i.get("wastedBytes", 0)),
                            "wastedMs": round(i.get("wastedMs", 0))
                        }
                        for i in items[:3]
                    ]
                    item["recommendation"] = f"移除 {len(items)} 个文件中未使用的JavaScript代码，可节省网络传输和解析时间"
                
                elif audit_id == "third-party-summary":
                    item["thirdParties"] = [
                        {
                            "entity": i.get("entity", {}).get("text", "") if isinstance(i.get("entity"), dict) else str(i.get("entity", "")),
                            "blockingTime": round(i.get("blockingTime", 0))
                        }
                        for i in items[:3]
                    ]
                    item["recommendation"] = f"优化 {len(items)} 个第三方资源的加载方式，使用异步加载或延迟加载"
        
        # 添加通用建议
        if "recommendation" not in item:
            recommendations = {
                "total-blocking-time": "将长任务拆分为较小的任务，使用 requestIdleCallback 或 Web Workers",
                "largest-contentful-paint": "优化 LCP 元素：预加载关键资源，优化服务器响应时间，使用 CDN",
                "cumulative-layout-shift": "避免布局偏移：为图像和视频设置尺寸属性，避免在现有内容上方插入内容",
                "first-contentful-paint": "优化首次内容绘制：减少阻塞渲染的资源，内联关键CSS",
                "server-response-time": "优化服务器性能：使用CDN，启用缓存，优化数据库查询",
                "speed-index": "提升视觉完成速度：优化关键渲染路径，延迟加载非关键资源",
                "non-composited-animations": "使用transform和opacity属性创建合成动画，避免触发布局和绘制"
            }
            item["recommendation"] = recommendations.get(audit_id, "参考 Lighthouse 文档获取详细优化建议")
        
        return item

    def analyze(self) -> Dict[str, Any]:
        """
        主分析方法：返回精简性能数据
        返回: {
          "timestamp": "...",
          "metrics": { ... },
          "resourceLoading": { ... }
        }
        """
        report = self.data
        audits = report.get("audits", {})
        artifacts = report.get("artifacts", {})

        result = {
            "timestamp": report.get("fetchTime", "unknown"),
            "metrics": {},
            "resourceLoading": {},
        }

        # ======== 1. 核心性能指标 ========
        # 直接从 audits 中提取核心指标
        if "first-contentful-paint" in audits:
            fcp_value = audits["first-contentful-paint"].get("numericValue")
            if fcp_value is not None:
                result["metrics"]["FCP"] = round(fcp_value)
        
        if "largest-contentful-paint" in audits:
            lcp_value = audits["largest-contentful-paint"].get("numericValue")
            if lcp_value is not None:
                result["metrics"]["LCP"] = round(lcp_value)
        
        if "total-blocking-time" in audits:
            tbt_value = audits["total-blocking-time"].get("numericValue")
            if tbt_value is not None:
                result["metrics"]["TBT"] = round(tbt_value)
        
        if "cumulative-layout-shift" in audits:
            cls_value = audits["cumulative-layout-shift"].get("numericValue")
            if cls_value is not None:
                result["metrics"]["CLS"] = round(cls_value, 3)  # CLS 保留3位小数
        
        if "speed-index" in audits:
            si_value = audits["speed-index"].get("numericValue")
            if si_value is not None:
                result["metrics"]["SI"] = round(si_value)
        
        if "interactive" in audits:
            tti_value = audits["interactive"].get("numericValue")
            if tti_value is not None:
                result["metrics"]["pageLoadTime"] = round(tti_value)

        # ======== 2. 渲染性能 ========
        if "bootup-time" in audits:
            scripting_time = sum(
                item.get("scripting", 0)
                for item in audits["bootup-time"]["details"]["items"]
            )
            result["metrics"]["jsExecutionTime"] = round(scripting_time)

        if "total-blocking-time" in audits:
            tbv = audits["total-blocking-time"].get("numericValue")
            if tbv is not None:
                result["metrics"]["mainThreadBlockedTime"] = round(tbv)

        # FPS
        try:
            trace_events = artifacts.get("traces", {}).get("defaultPass", {}).get("traceEvents", [])
            fps = self._calculate_fps_from_trace(trace_events)
            result["metrics"]["fps"] = fps if fps else None
        except Exception as e:
            print(f"[LighthouseAnalyzer] FPS calculation failed: {e}")
            result["metrics"]["fps"] = None

        # ======== 3. 资源加载分析 ========
        result["resourceLoading"] = self._analyze_resource_loading(audits)

        # ======== 4. API接口分析 ========
        result["apiMetrics"] = self._analyze_api_requests(audits)

        # ======== 5. 诊断结果 ========
        result["diagnostics"] = self._analyze_diagnostics(audits)

        # ======== 6. 返回最终结果 ========
        return result





# with open("src/app/service/test.json", "r", encoding="utf-8") as f:
#     data = json.load(f)
# analyzer = LighthouseAnalyzer(data)
# result = analyzer.analyze()
# print(result)
