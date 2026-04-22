import lighthouse from 'lighthouse';
import { launch } from 'chrome-launcher';
import puppeteer from 'puppeteer';
import fs from 'fs';
import { writeFile } from 'fs/promises';
import { fileURLToPath } from 'url';
import path from 'path';
import fetch from 'node-fetch';

// 解决 __dirname in ES module scope 的问题
const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);

// 添加进程清理处理
const cleanupResources = async (browser, chrome) => {
    try {
        if (browser) {
            try {
                const pages = await browser.pages();
                for (const page of pages) {
                    try {
                        if (!page.isClosed()) {
                            await page.close();
                        }
                    } catch (error) {
                        // 忽略页面关闭错误
                    }
                }
                await browser.disconnect();
            } catch (error) {
                // 忽略浏览器清理错误
            }
        }
        if (chrome) {
            try {
                // Linux环境下使用SIGTERM优雅关闭
                await chrome.kill('SIGTERM');
                await new Promise(resolve => setTimeout(resolve, 2000));
            } catch (error) {
                try {
                    // 如果优雅关闭失败，强制关闭
                    await chrome.kill('SIGKILL');
                } catch (forceError) {
                    // 忽略强制关闭错误
                }
            }
        }
    } catch (error) {
        // 忽略所有清理错误
    }
};

// 全局变量来跟踪资源
let globalBrowser = null;
let globalChrome = null;

// Linux环境下的进程清理
process.on('SIGINT', async () => {
    await cleanupResources(globalBrowser, globalChrome);
    process.exit(0);
});

process.on('SIGTERM', async () => {
    await cleanupResources(globalBrowser, globalChrome);
    process.exit(0);
});

process.on('exit', () => {
    // 同步清理
    if (globalChrome) {
        try {
            globalChrome.kill('SIGKILL');
        } catch (error) {
            // 忽略清理错误
        }
    }
});

// 添加重试连接Chrome的函数
async function connectToChromeWithRetry(port, maxRetries = 10, delay = 2000) {
    for (let i = 0; i < maxRetries; i++) {
        try {
            // 先检查Chrome是否真的启动了
            const resp = await fetch(`http://127.0.0.1:${port}/json/version`, {
                timeout: 5000
            });
            
            if (!resp.ok) {
                throw new Error(`HTTP ${resp.status}: ${resp.statusText}`);
            }
            
            const { webSocketDebuggerUrl } = await resp.json();
            
            if (!webSocketDebuggerUrl) {
                throw new Error('No webSocketDebuggerUrl in response');
            }
            
            const browser = await puppeteer.connect({
                browserWSEndpoint: webSocketDebuggerUrl,
                ignoreHTTPSErrors: true
            });
            
            console.error(`成功连接到Chrome (尝试 ${i + 1}/${maxRetries})`);
            return browser;
        } catch (error) {
            console.error(`连接Chrome尝试 ${i + 1}/${maxRetries} 失败:`, error.message);
            if (i === maxRetries - 1) {
                throw new Error(`Failed to connect to Chrome after ${maxRetries} attempts: ${error.message}`);
            }
            console.error(`等待 ${delay}ms 后重试...`);
            await new Promise(resolve => setTimeout(resolve, delay));
        }
    }
}

async function runLighthouse() {
    const args = process.argv.slice(2);
    const url = args[0];
    const options = JSON.parse(args[1] || '{}');
    const cookies = options.cookies || [];
    const outputPath = options.outputPath;
    if (!outputPath) {
        throw new Error('outputPath is required');
    }
    const isDesktop = options.device !== 'mobile';
    const categories = options.categories || ['performance','accessibility','best-practices','seo'];
    const locale = options.locale || 'zh-CN';

    let chrome;
    let browser;
    let page;
    
    try {
        // 启动 Chrome - 尝试启用GPU加速
        chrome = await launch({
            chromeFlags: [
                '--no-sandbox',
                '--disable-gpu',
                '--disable-dev-shm-usage',
                '--window-size=1350,940',
                '--disable-web-security',
                '--disable-features=TranslateUI',
                '--disable-ipc-flooding-protection',
                '--disable-background-timer-throttling',
                '--disable-renderer-backgrounding',
                '--disable-backgrounding-occluded-windows',
                '--disable-extensions',
                '--disable-plugins',
                '--disable-default-apps',
                '--no-first-run',
                '--disable-translate',
                '--disable-background-networking',
                '--headless=new', // 确保使用新的无头模式
                '--disable-setuid-sandbox',
                '--disable-accelerated-2d-canvas',
                '--no-zygote',
                '--disable-software-rasterizer',
                '--disable-background-timer-throttling',
                '--disable-backgrounding-occluded-windows',
                '--disable-renderer-backgrounding',
                '--memory-pressure-off',
                '--max_old_space_size=4096'
            ]
        });

        globalChrome = chrome;

        // 等待Chrome完全启动，特别是在Linux环境下
        console.error('Chrome启动完成，等待服务就绪...');
        await new Promise(resolve => setTimeout(resolve, 3000));

        // 连接 Puppeteer - 使用重试机制
        browser = await connectToChromeWithRetry(chrome.port);
        globalBrowser = browser;

        // 注入 Cookie 并充分预热页面
        page = await browser.newPage();
        if (cookies.length > 0) {
            await page.setCookie(...cookies);
        }
        
        // 充分预热页面 - 关键改进 (Linux环境优化)
        console.error('开始预热页面，确保所有资源完全加载...');
        
        // 第一次访问：让页面完全加载并缓存资源 (Linux环境使用更宽松的等待策略)
        try {
            await page.goto(url, { 
                waitUntil: 'networkidle2',  // 更宽松的条件：500ms内最多2个请求
                timeout: 90000  // 增加超时时间到90秒
            });
        } catch (error) {
            // 如果networkidle2也超时，尝试更基础的load事件
            console.error('networkidle2超时，尝试基础load策略:', error.message);
            await page.goto(url, { 
                waitUntil: 'load', 
                timeout: 60000 
            });
        }
        
        // 等待所有异步脚本和延迟加载内容 (Linux环境缩短等待时间)
        await new Promise(resolve => setTimeout(resolve, 5000));
        
        // 滚动页面确保所有延迟加载内容都触发 (Linux环境添加超时保护)
        try {
            await Promise.race([
                page.evaluate(() => {
                    return new Promise((resolve) => {
                        let totalHeight = 0;
                        const distance = 100;
                        const timer = setInterval(() => {
                            try {
                                const scrollHeight = document.body.scrollHeight;
                                window.scrollBy(0, distance);
                                totalHeight += distance;

                                if(totalHeight >= scrollHeight){
                                    clearInterval(timer);
                                    window.scrollTo(0, 0); // 回到顶部
                                    resolve();
                                }
                            } catch (err) {
                                clearInterval(timer);
                                resolve();
                            }
                        }, 100);
                    });
                }),
                // 添加超时保护，防止滚动卡住
                new Promise(resolve => setTimeout(resolve, 15000))
            ]);
        } catch (error) {
            console.error('页面滚动出错，跳过:', error.message);
        }
        
        // 再等待一段时间确保页面完全稳定 (Linux环境缩短等待时间)
        await new Promise(resolve => setTimeout(resolve, 2000));
        
        console.error('页面预热完成，所有资源应已完全加载');

        // 模拟Chrome开发者工具的默认Lighthouse配置
        const { lhr, report } = await lighthouse(url, {
            output: 'html',
            logLevel: 'info'
        }, {
            extends: 'lighthouse:default',
            settings: {
                onlyCategories: categories,
                locale: locale,  // 设置报告语言
                formFactor: 'desktop',  // 强制桌面模式，匹配开发者工具
                throttlingMethod: 'simulate',  // 恢复模拟throttling
                screenEmulation: {
                    mobile: false,
                    width: 1350,
                    height: 940,
                    deviceScaleFactor: 1,
                    disabled: false,
                },
                // 恢复无限制的throttling配置
                throttling: {
                    rttMs: 0,  // 无网络延迟
                    throughputKbps: 0,  // 无带宽限制
                    uploadThroughputKbps: 0,  // 无上传限制
                    cpuSlowdownMultiplier: 1,  // 无CPU限制
                    requestLatencyMs: 0,  // 无请求延迟
                    downloadThroughputKbps: 0  // 无下载限制
                },
                // 仅增加页面加载超时时间，解决慢速页面问题
                maxWaitForLoad: 90000,  // 页面加载最大等待90秒（默认45秒）
                // 跳过有问题的指标，避免Lantern模拟引擎错误
                skipAudits: []
                
            }
        }, page); // 传入page对象确保cookie生效

        if (!lhr) {
            throw new Error('Lighthouse did not return a result.');
        }

        // 从 Lighthouse 结果中提取网络数据
        const networkData = [];
        if (lhr.audits && lhr.audits['network-requests'] && lhr.audits['network-requests'].details) {
            const networkRequests = lhr.audits['network-requests'].details.items || [];
            
            const API_PREFIXES = [
                "https://api.spotterio.com",
                "https://api.dev.spotterio.com",
                "https://api.tst.spotterio.com"
            ];

            for (const request of networkRequests) {
                if (request.url && API_PREFIXES.some(prefix => request.url.startsWith(prefix))) {
                    networkData.push({
                        url: request.url,
                        method: request.method || 'GET',
                        resourceType: request.resourceType || 'unknown',
                        status: request.statusCode || 0,
                        duration: Math.round(request.networkEndTime - request.networkRequestTime) || 0,
                        size: request.transferSize || 0,
                        timing: {
                            networkRequestTime: request.networkRequestTime,
                            networkEndTime: request.networkEndTime,
                        }
                    });
                }
            }
        }

        const reportHtml = report;
        const reportJson = JSON.stringify(lhr, null, 2);

        // 确保报告目录存在
        await fs.promises.mkdir(path.dirname(outputPath), { recursive: true });
        
        // 保存报告
        await writeFile(`${outputPath}.report.html`, reportHtml);
        await writeFile(`${outputPath}.report.json`, reportJson);
        await writeFile(
            `${outputPath}.network.json`,
            JSON.stringify({
                timestamp: new Date().toISOString(),
                url: url,
                requests: networkData
            })
        );

        // 只输出JSON到stdout，确保格式正确
        const result = {
            status: 'success',
            reportPaths: {
                html: `${outputPath}.report.html`,
                json: `${outputPath}.report.json`,
                network: `${outputPath}.network.json`
            }
        };
        
        console.log(JSON.stringify(result));

    } catch (error) {
        const errorResult = {
            status: 'error',
            error: error.message,
            stack: error.stack,
        };
        console.error(JSON.stringify(errorResult));
        process.exit(1);
    } finally {
        // 简化的资源清理逻辑
        await cleanupResources(browser, chrome);
        globalBrowser = null;
        globalChrome = null;
    }
}

runLighthouse();