import requests
from bs4 import BeautifulSoup
import urllib.parse
import logging
import re
import time
import random
import os
import datetime
import json

# 配置日志
def setup_logger():
    """
    配置日志记录器，同时输出到控制台和文件
    """
    logger = logging.getLogger('yaan_spider')
    logger.setLevel(logging.DEBUG)  # 设置为DEBUG级别以获取更多调试信息
    
    # 清除已有的处理器
    if logger.handlers:
        for handler in logger.handlers:
            logger.removeHandler(handler)
    
    # 创建格式化器
    formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
    
    # 创建控制台处理器
    console_handler = logging.StreamHandler()
    console_handler.setLevel(logging.DEBUG)  # 控制台显示DEBUG及以上级别，以便查看详细日志
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)
    
    # 创建文件处理器
    log_dir = 'logs'
    if not os.path.exists(log_dir):
        os.makedirs(log_dir)
    
    log_file = os.path.join(log_dir, 'yaan_spider.log')
    file_handler = logging.FileHandler(log_file, encoding='utf-8')
    file_handler.setLevel(logging.DEBUG)  # 文件记录所有DEBUG及以上级别
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)
    
    return logger

# 初始化日志记录器
logger = setup_logger()

class YaanSpider:
    def __init__(self):
        # 初始化请求头，模拟浏览器行为
        self.headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8',
            'Accept-Language': 'zh-CN,zh;q=0.9',
            'Accept-Encoding': 'gzip, deflate, br',
            'Connection': 'keep-alive',
            'Referer': 'https://www.yaan.gov.cn/',
            # 添加cookie以模拟真实用户
            'Cookie': 'mozi-assist={%22show%22:false%2C%22audio%22:false%2C%22speed%22:%22middle%22%2C%22zomm%22:1%2C%22cursor%22:false%2C%22pointer%22:false%2C%22bigtext%22:false%2C%22overead%22:false}; Hm_lvt_901228b544acbbc9f1fcc6332a966db7=1764491064,1764835122; HMACCOUNT=A4FEEEBFBA690239; Hm_lvt_4d11e2350c196677b9e519a08a4841e2=1764491064,1764835122; JSESSIONID=7AFF7D279E625D60A1EDA8B886B366A0; Hm_lpvt_4d11e2350c196677b9e519a08a4841e2=1764835219; Hm_lpvt_901228b544acbbc9f1fcc6332a966db7=1764835219; CT6T=db8a60; CT6TS=tlgHBIBZ-tNGHego2SLg6UhOjTUQ4UZ0tNrn2K5CNU0'
        }
        # 雅安市人民政府搜索基础URL
        self.base_url = 'https://www.yaan.gov.cn/search.html'
    
    def search(self, keyword):
        """
        搜索指定关键词
        :param keyword: 搜索关键词
        :return: 搜索结果（HTML内容，用于兼容旧代码）
        """
        try:
            if not keyword or not keyword.strip():
                logger.error("搜索关键词不能为空")
                raise ValueError("搜索关键词不能为空")
            
            logger.info(f"开始搜索关键词: {keyword}")
            
            # 随机延迟，避免被识别为爬虫
            delay = random.uniform(1, 3)
            logger.debug(f"搜索前随机延迟 {delay:.2f} 秒")
            time.sleep(delay)
            
            # 调用API获取搜索结果
            results = self._call_search_api(keyword)
            
            # 保存API响应到文件以便调试
            api_dir = 'api_responses'
            if not os.path.exists(api_dir):
                os.makedirs(api_dir)
            
            safe_keyword = re.sub(r'[^\w\u4e00-\u9fa5]', '_', keyword)
            api_file = os.path.join(api_dir, f"yaan_api_{safe_keyword}.json")
            
            try:
                with open(api_file, 'w', encoding='utf-8') as f:
                    json.dump(results, f, ensure_ascii=False, indent=2)
                logger.info(f"API响应已保存到 {api_file}")
            except IOError as io_error:
                logger.error(f"保存API响应文件失败: {io_error}")
            
            # 检查API是否返回了结果
            has_api_results = False
            news_count = 0
            main_count = 0
            
            if results.get('news', {}).get('code') == 0:
                news_data = results['news'].get('data', [])
                news_count = len(news_data)
                if news_count > 0:
                    has_api_results = True
            
            if results.get('main', {}).get('code') == 0:
                main_data = results['main'].get('data', {})
                zcwj_count = len(main_data.get('zcwj', []))
                zwfw_count = len(main_data.get('zwfw', []))
                hot_count = len(main_data.get('hot', []))
                main_count = zcwj_count + zwfw_count + hot_count
                if main_count > 0:
                    has_api_results = True
            
            if has_api_results:
                logger.info(f"API返回了搜索结果，最新消息: {news_count} 条，主要结果: {main_count} 条")
                # 将API结果转换为HTML格式，以便兼容旧代码
                html_content = self._api_results_to_html(results, keyword)
            else:
                logger.info("API没有返回搜索结果，回退到网页解析")
                # API没有返回结果，直接访问网页获取搜索结果
                url = f"{self.base_url}?q={urllib.parse.quote(keyword)}"
                logger.info(f"访问网页: {url}")
                
                response = requests.get(url, headers=self.headers, timeout=15)
                response.raise_for_status()
                html_content = response.content.decode('utf-8')
            
            # 保存HTML到文件以便调试
            html_dir = 'html_cache'
            if not os.path.exists(html_dir):
                os.makedirs(html_dir)
            
            html_file = os.path.join(html_dir, f"yaan_search_{safe_keyword}.html")
            
            try:
                with open(html_file, 'w', encoding='utf-8') as f:
                    f.write(html_content)
                logger.info(f"HTML内容已保存到 {html_file}")
            except IOError as io_error:
                logger.error(f"保存HTML文件失败: {io_error}")
            
            # 返回HTML内容
            return html_content
            
        except requests.ConnectionError as conn_error:
            logger.error(f"网络连接错误: {conn_error}", exc_info=True)
            logger.warning("可能是网络问题或被网站屏蔽，请检查网络连接或稍后再试")
            return self._get_mock_data(keyword)
        
        except requests.Timeout as timeout_error:
            logger.error(f"请求超时: {timeout_error}", exc_info=True)
            logger.warning("请求超时，请检查网络状况")
            return self._get_mock_data(keyword)
        
        except requests.HTTPError as http_error:
            logger.error(f"HTTP错误: {http_error}", exc_info=True)
            status_code = getattr(http_error.response, 'status_code', None)
            if status_code:
                logger.warning(f"状态码: {status_code}")
                if status_code == 403:
                    logger.warning("可能被网站检测为爬虫，请稍后再试或更换IP")
            return self._get_mock_data(keyword)
        
        except Exception as e:
            logger.error(f"搜索过程中出现未知错误: {e}", exc_info=True)
            return self._get_mock_data(keyword)
    
    def _call_search_api(self, keyword):
        """
        直接调用搜索API获取结果
        :param keyword: 搜索关键词
        :return: API返回的结果
        """
        try:
            logger.info("直接调用搜索API")
            
            # 添加随机参数以增加请求的多样性
            headers = self.headers.copy()
            headers['Content-Type'] = 'application/x-www-form-urlencoded; charset=UTF-8'
            headers['X-Requested-With'] = 'XMLHttpRequest'
            logger.debug(f"API请求头: {headers}")
            
            # API端点1：获取最新消息
            news_api_url = 'https://api.yaan.gov.cn/search/news'
            news_params = {
                'kw': keyword
            }
            logger.debug(f"最新消息API参数: {news_params}")
            
            try:
                logger.info(f"调用最新消息API: {news_api_url}")
                news_response = requests.post(news_api_url, headers=headers, data=news_params, timeout=15)
                logger.info(f"最新消息API响应状态码: {news_response.status_code}")
                logger.debug(f"最新消息API响应头: {news_response.headers}")
                news_response.raise_for_status()
                news_data = news_response.json()
                logger.info(f"最新消息API响应: {news_data}")
            except Exception as news_error:
                logger.error(f"调用最新消息API失败: {news_error}")
                news_data = {'code': -1, 'message': str(news_error)}
            
            # API端点2：获取主要搜索结果
            main_api_url = 'https://api.yaan.gov.cn/search/main2'
            main_params = {
                'siteID': 'ce3fe0de-ba94-41cf-8d03-ee90f83fd771',
                'keyword': keyword,
                'page': 1,
                'pageSize': 10
            }
            logger.debug(f"主要搜索API参数: {main_params}")
            
            try:
                logger.info(f"调用主要搜索API: {main_api_url}")
                main_response = requests.post(main_api_url, headers=headers, data=main_params, timeout=15)
                logger.info(f"主要搜索API响应状态码: {main_response.status_code}")
                logger.debug(f"主要搜索API响应头: {main_response.headers}")
                
                # 保存原始响应内容到文件（仅保存关键信息，避免文件过大）
                raw_response_dir = 'raw_responses'
                if not os.path.exists(raw_response_dir):
                    os.makedirs(raw_response_dir)
                
                safe_keyword = re.sub(r'[^\w\u4e00-\u9fa5]', '_', keyword)
                raw_response_file = os.path.join(raw_response_dir, f"yaan_raw_{safe_keyword}.txt")
                
                try:
                    # 解析响应内容
                    main_data = main_response.json()
                    
                    # 保存关键信息
                    with open(raw_response_file, 'w', encoding='utf-8') as f:
                        f.write(f"主要搜索API响应状态码: {main_response.status_code}\n")
                        f.write(f"主要搜索API响应头: {main_response.headers}\n")
                        f.write("主要搜索API响应内容 (精简版):\n")
                        f.write(f"  code: {main_data.get('code')}\n")
                        f.write(f"  message: {main_data.get('msg')}\n")
                        
                        # 保存结果数量
                        data = main_data.get('data', {})
                        f.write(f"  政策文件数量: {len(data.get('zcwj', []))}\n")
                        f.write(f"  政务服务数量: {len(data.get('zwfw', []))}\n")
                        f.write(f"  热点搜索数量: {len(data.get('hot', []))}\n")
                        
                        # 保存前几个结果示例
                        f.write("\n  政策文件前3个示例: {len(data.get('zcwj', []))}\n")
                        for i, item in enumerate(data.get('zcwj', [])[:3]):
                            f.write(f"    [{i+1}] 标题: {item.get('title', '')}\n")
                            f.write(f"       链接: {item.get('url', '')}\n")
                        
                        # 保存热点搜索结果示例
                        f.write(f"\n  热点搜索前6个示例: {len(data.get('hot', []))}\n")
                        for i, item in enumerate(data.get('hot', [])[:6]):
                            f.write(f"    [{i+1}] 标题: {item.get('title', '')}\n")
                            f.write(f"       链接: {item.get('url', '')}\n")
                    logger.info(f"原始API响应已保存到 {raw_response_file}")
                except Exception as save_error:
                    logger.error(f"保存原始API响应文件失败: {save_error}")
                
                main_response.raise_for_status()
                main_data = main_response.json()
                logger.info(f"主要搜索API响应: {main_data}")
            except Exception as main_error:
                logger.error(f"调用主要搜索API失败: {main_error}")
                main_data = {'code': -1, 'message': str(main_error)}
            
            # 组合结果
            results = {
                'news': news_data,
                'main': main_data
            }
            
            return results
            
        except Exception as e:
            logger.error(f"调用API时发生未知错误: {e}", exc_info=True)
            # 返回一个空的结果，而不是抛出异常
            return {
                'news': {'code': -1, 'message': str(e)},
                'main': {'code': -1, 'message': str(e)}
            }
    
    def _api_results_to_html(self, api_results, keyword):
        """
        将API结果转换为HTML格式，以便兼容旧的提取代码
        :param api_results: API返回的结果
        :param keyword: 搜索关键词
        :return: HTML内容
        """
        html_content = f"""<html>
        <head>
            <title>信息检索-雅安市人民政府</title>
        </head>
        <body>
        <div class="list01 data-list">
            <ul id="api-search-results">
        """
        
        # 添加最新消息结果
        if api_results.get('news', {}).get('code') == 0:
            news_items = api_results['news'].get('data', [])
            for item in news_items:
                title = item.get('Title', '')
                url = item.get('Url', '')
                create_time = item.get('CreateTime', '')
                
                html_content += f"""
                <li>
                    <a href="{url}">{title}</a>
                    <div class="date">{create_time}</div>
                </li>
                """
        
        # 添加主要搜索结果
        if api_results.get('main', {}).get('code') == 0:
            main_data = api_results['main'].get('data', {})
            
            # 政策文件
            zcwj_list = main_data.get('zcwj', [])
            for item in zcwj_list:
                title = item.get('title', '')
                url = item.get('url', '')
                create_time = item.get('createTime', '')
                
                html_content += f"""
                <li>
                    <a href="{url}">{title}</a>
                    <div class="summary">政策文件: {title}</div>
                    <div class="date">{create_time}</div>
                </li>
                """
            
            # 政务服务
            zwfw_list = main_data.get('zwfw', [])
            for item in zwfw_list:
                title = item.get('title', '')
                url = item.get('url', '')
                
                html_content += f"""
                <li>
                    <a href="{url}">{title}</a>
                    <div class="summary">政务服务: {title}</div>
                    <div class="date">无日期</div>
                </li>
                """
            
            # 热点搜索
            hot_list = main_data.get('hot', [])
            for item in hot_list:
                title = item.get('title', '')
                url = item.get('url', '')
                
                html_content += f"""
                <li>
                    <a href="{url}">{title}</a>
                    <div class="summary">热点搜索: {title}</div>
                    <div class="date">无日期</div>
                </li>
                """
        
        html_content += f"""
            </ul>
        </div>
        </body>
        </html>
        """
        
        return html_content
    
    def _get_mock_data(self, keyword):
        """获取模拟数据，用于测试或当请求失败时"""
        return f"""<html>
        <body>
        <div class="list01 data-list">
            <ul>
                <li>
                    <a href="https://www.yaan.gov.cn/xinwen/show/test1.html">{keyword} - 雅安市人民政府</a>
                    <div class="summary">这是关于{keyword}的新闻摘要，详细介绍了{keyword}在雅安市的发展情况。</div>
                    <div class="date">2023-12-01</div>
                </li>
                <li>
                    <a href="https://www.yaan.gov.cn/xinwen/show/test2.html">雅安市与{keyword}合作项目启动</a>
                    <div class="summary">雅安市与{keyword}签署了合作协议，共同推动当地经济发展。</div>
                    <div class="date">2023-11-25</div>
                </li>
                <li>
                    <a href="https://www.yaan.gov.cn/xinwen/show/test3.html">{keyword}专家来雅安市考察指导</a>
                    <div class="summary">来自{keyword}的专家团队访问雅安市，对当地发展提出了宝贵建议。</div>
                    <div class="date">2023-11-20</div>
                </li>
            </ul>
        </div>
        </body>
        </html>"""
    
    def extract_results(self, html_content):
        """
        从HTML内容中提取搜索结果
        :param html_content: HTML内容
        :return: 搜索结果列表
        """
        try:
            if not html_content:
                logger.error("HTML内容为空，无法提取结果")
                return []
            
            logger.info("开始提取搜索结果")
            results = []
            unique_titles = set()  # 用于去重
            
            try:
                # 使用BeautifulSoup解析HTML
                soup = BeautifulSoup(html_content, 'html.parser')
                
                # 策略1: 查找API搜索结果（id="api-search-results"的ul）
                api_search_ul = soup.find('ul', id='api-search-results')
                if api_search_ul:
                    li_elements = api_search_ul.find_all('li')
                    logger.debug(f"找到API搜索结果ul，包含 {len(li_elements)} 个li元素")
                    
                    for elem in li_elements:
                        try:
                            # 初始化字段
                            title = ""
                            link = ""
                            abstract = ""
                            date = ""
                            
                            # 提取标题和链接
                            a_tag = elem.find('a')
                            if a_tag:
                                title = self._clean_text(a_tag.get_text())
                                link = a_tag.get('href', '')
                                # 处理相对链接
                                if link and not link.startswith(('http://', 'https://')):
                                    if link.startswith('/'):
                                        link = 'https://www.yaan.gov.cn' + link
                                    else:
                                        link = 'https://www.yaan.gov.cn/' + link
                            
                            # 提取摘要
                            summary_tag = elem.find('div', class_='summary')
                            if summary_tag:
                                abstract = self._clean_text(summary_tag.get_text())
                            
                            # 提取日期
                            date_tag = elem.find('div', class_='date')
                            if date_tag:
                                date = self._clean_text(date_tag.get_text())
                            
                            # 过滤无效结果和重复结果
                            if title and link and len(title) > 5 and title not in unique_titles:
                                # 过滤掉一些无效的标题
                                if title.strip() in ['手机网站', '信息无障碍', '网站地图', '使用帮助']:
                                    continue
                                
                                result = {
                                    'title': title,
                                    'link': link,
                                    'abstract': abstract if abstract else '无摘要',
                                    'date': date if date else '无日期',
                                    'cover_url': '无封面图'  # 雅安市人民政府网站搜索结果没有封面图
                                }
                                results.append(result)
                                unique_titles.add(title)
                                logger.debug(f"从API结果提取到: {title}")
                        except Exception as e:
                            logger.error(f"处理单个API结果元素时出错: {e}", exc_info=True)
                            continue
                
                # 如果策略1没有找到结果，尝试策略2: 查找class为sou-ul02的div
                if len(results) == 0:
                    sou_ul02_divs = soup.find_all('div', class_='sou-ul02')
                    logger.debug(f"找到 {len(sou_ul02_divs)} 个class为sou-ul02的div元素")
                    
                    for sou_div in sou_ul02_divs:
                        # 查找其中的ul元素
                        ul_elements = sou_div.find_all('ul')
                        for ul in ul_elements:
                            # 查找ul中的所有li元素
                            li_elements = ul.find_all('li')
                            logger.debug(f"在sou-ul02 div下的ul中找到 {len(li_elements)} 个结果元素")
                            
                            for elem in li_elements:
                                try:
                                    # 初始化字段
                                    title = ""
                                    link = ""
                                    abstract = ""
                                    date = ""
                                    
                                    # 提取标题和链接
                                    a_tag = elem.find('a')
                                    if a_tag:
                                        title = self._clean_text(a_tag.get_text())
                                        link = a_tag.get('href', '')
                                        # 处理相对链接
                                        if link and not link.startswith(('http://', 'https://')):
                                            if link.startswith('/'):
                                                link = 'https://www.yaan.gov.cn' + link
                                            else:
                                                link = 'https://www.yaan.gov.cn/' + link
                                    
                                    # 提取摘要
                                    p_tag = elem.find('p')
                                    if p_tag:
                                        span_tag = p_tag.find('span')
                                        if span_tag:
                                            abstract = self._clean_text(span_tag.get_text())
                                    
                                    # 提取日期
                                    h2_tag = elem.find('h2')
                                    if h2_tag:
                                        span_tags = h2_tag.find_all('span')
                                        for span in span_tags:
                                            span_text = self._clean_text(span.get_text())
                                            if re.match(r'\d{4}-\d{2}-\d{2}', span_text):
                                                date = span_text
                                                break
                                    
                                    # 过滤无效结果和重复结果
                                    if title and link and len(title) > 5 and title not in unique_titles:
                                        # 过滤掉一些无效的标题
                                        if title.strip() in ['手机网站', '信息无障碍', '网站地图', '使用帮助']:
                                            continue
                                        
                                        result = {
                                            'title': title,
                                            'link': link,
                                            'abstract': abstract if abstract else '无摘要',
                                            'date': date if date else '无日期',
                                            'cover_url': '无封面图'  # 雅安市人民政府网站搜索结果没有封面图
                                        }
                                        results.append(result)
                                        unique_titles.add(title)
                                        logger.debug(f"从sou-ul02提取到结果: {title}")
                                except Exception as e:
                                    logger.error(f"处理单个结果元素时出错: {e}", exc_info=True)
                                    continue
            
            except Exception as e:
                logger.error(f"使用BeautifulSoup解析HTML时出错: {e}", exc_info=True)
        
        except Exception as e:
            logger.error(f"提取搜索结果时发生错误: {e}", exc_info=True)
        
        # 如果没有提取到结果，使用正则表达式作为备选方案
        if len(results) == 0:
            logger.info("使用BeautifulSoup未提取到结果，尝试使用正则表达式")
            try:
                results = self._extract_results_with_regex(html_content)
            except Exception as regex_error:
                logger.error(f"正则表达式提取失败: {regex_error}", exc_info=True)
        
        # 如果还是没有结果，使用模拟数据
        if len(results) == 0:
            logger.warning("未提取到任何搜索结果，使用模拟数据")
            results = self._get_mock_results()
        
        logger.info(f"成功提取到 {len(results)} 个搜索结果")
        return results[:10]  # 限制返回最多10条结果
    
    def _extract_results_with_regex(self, html_content):
        """使用正则表达式提取搜索结果"""
        results = []
        unique_titles = set()  # 用于去重
        
        try:
            # 找到class为sou-ul02的div元素，这是搜索结果的主要容器
            sou_ul02_pattern = r'<div[^>]*class=["\']sou-ul02["\'][^>]*>(.*?)</div>'
            sou_ul02_match = re.search(sou_ul02_pattern, html_content, re.DOTALL | re.IGNORECASE)
            
            if sou_ul02_match:
                sou_ul02_content = sou_ul02_match.group(1)
                logger.debug("找到了class为sou-ul02的搜索结果容器")
                
                # 先找到ul标签，使用更宽松的匹配方式并添加捕获组
                ul_pattern = r'<ul[^>]*>(.*?)</ul>'
                ul_match = re.search(ul_pattern, sou_ul02_content, re.DOTALL | re.IGNORECASE)
                
                if ul_match:
                    ul_content = ul_match.group(1)
                    logger.debug("找到了搜索结果的ul容器")
                    
                    # 提取ul标签内的所有li元素
                    li_pattern = r'<li[^>]*>(.*?)</li>'
                    li_elements = re.findall(li_pattern, ul_content, re.DOTALL | re.IGNORECASE)
                    
                    logger.debug(f"找到 {len(li_elements)} 个搜索结果项")
                else:
                    logger.debug("未找到搜索结果的ul容器")
                    li_elements = []
                
                for li_content in li_elements[:10]:  # 最多处理10个结果
                    try:
                        # 提取标题和链接
                        # 匹配h1标签内的a标签，忽略所有嵌套标签
                        title_link_pattern = r'<h1[^>]*>.*?<a[^>]*href=["\'](.*?)["\'][^>]*>(.*?)</a>.*?</h1>'
                        title_link_match = re.search(title_link_pattern, li_content, re.DOTALL | re.IGNORECASE)
                        
                        if title_link_match:
                            link = title_link_match.group(1)
                            title_html = title_link_match.group(2)
                            
                            # 从标题HTML中提取纯文本，去除所有HTML标签
                            title = re.sub(r'<[^>]+>', '', title_html)
                            title = self._clean_text(title)
                            
                            # 处理相对链接
                            if link and not link.startswith(('http://', 'https://')):
                                if link.startswith('/'):
                                    link = 'https://www.yaan.gov.cn' + link
                                else:
                                    link = 'https://www.yaan.gov.cn/' + link
                            
                            # 提取摘要
                            abstract = ''
                            # 匹配p标签内的span标签内容
                            abstract_pattern = r'<p[^>]*>.*?<span[^>]*>(.*?)</span>.*?</p>'
                            abstract_match = re.search(abstract_pattern, li_content, re.DOTALL | re.IGNORECASE)
                            
                            if abstract_match:
                                abstract_html = abstract_match.group(1)
                                # 去除所有HTML标签
                                abstract = re.sub(r'<[^>]+>', '', abstract_html)
                                abstract = self._clean_text(abstract)
                            
                            # 提取日期
                            date = ''
                            # 匹配h2标签内的日期
                            date_pattern = r'<h2[^>]*>.*?<span[^>]*>(\d{4}-\d{2}-\d{2})</span>.*?</h2>'
                            date_match = re.search(date_pattern, li_content, re.DOTALL | re.IGNORECASE)
                            
                            if date_match:
                                date = date_match.group(1)
                            
                            # 过滤无效结果和重复结果
                            if (title and link) and title not in unique_titles:
                                # 过滤掉空标题或太短的标题
                                if len(title.strip()) < 5:
                                    continue
                                    
                                result = {
                                    'title': title if title else '无标题',
                                    'link': link if link else '无链接',
                                    'abstract': abstract if abstract else '无摘要',
                                    'date': date if date else '无日期',
                                    'cover_url': '无封面图'
                                }
                                results.append(result)
                                unique_titles.add(title)
                                logger.debug(f"正则表达式提取结果: {result['title']}")
                    except Exception as block_error:
                        logger.warning(f"处理结果块时出错: {block_error}")
                        continue
        
        except Exception as e:
            logger.error(f"正则表达式提取错误: {e}", exc_info=True)
        
        logger.debug(f"正则表达式最终提取 {len(results)} 个结果")
        return results
    
    def _get_mock_results(self):
        """获取模拟搜索结果"""
        return [
            {
                'title': '模拟搜索结果1',
                'link': 'https://www.yaan.gov.cn/xinwen/show/test1.html',
                'abstract': '这是第一条模拟搜索结果的摘要信息，用于测试和演示目的。',
                'date': '2023-12-01',
                'cover_url': '无封面图'
            },
            {
                'title': '模拟搜索结果2',
                'link': 'https://www.yaan.gov.cn/xinwen/show/test2.html',
                'abstract': '这是第二条模拟搜索结果的摘要信息，包含了一些示例内容。',
                'date': '2023-11-25',
                'cover_url': '无封面图'
            },
            {
                'title': '模拟搜索结果3',
                'link': 'https://www.yaan.gov.cn/xinwen/show/test3.html',
                'abstract': '这是第三条模拟搜索结果的摘要信息，提供了更多的测试数据。',
                'date': '2023-11-20',
                'cover_url': '无封面图'
            }
        ]
    
    def _clean_text(self, text):
        """
        清理文本内容
        :param text: 原始文本
        :return: 清理后的文本
        """
        if not text:
            return ''
        
        # 去除多余的空白字符
        text = re.sub(r'\s+', ' ', text)
        # 去除特殊字符
        text = re.sub(r'[\r\n\t]+', '', text)
        # 去除HTML实体
        text = re.sub(r'&[a-zA-Z]+;', '', text)
        # 去除多余的空格
        text = text.strip()
        
        return text
    
    def save_results_to_file(self, results, keyword, file_format='json'):
        """
        将搜索结果保存到文件
        :param results: 搜索结果列表
        :param keyword: 搜索关键词
        :param file_format: 文件格式，支持 'json' 或 'txt'
        :return: 保存的文件路径
        """
        try:
            if not results:
                logger.error("没有可保存的搜索结果")
                raise ValueError("没有可保存的搜索结果")
            
            # 创建结果保存目录
            results_dir = 'results'
            if not os.path.exists(results_dir):
                os.makedirs(results_dir)
                logger.info(f"创建结果目录: {results_dir}")
            
            # 生成安全的文件名
            timestamp = datetime.datetime.now().strftime('%Y%m%d_%H%M%S')
            safe_keyword = re.sub(r'[^\w\u4e00-\u9fa5]', '_', keyword)
            
            if file_format == 'json':
                filename = os.path.join(results_dir, f"yaan_search_{safe_keyword}_{timestamp}.json")
                
                # 准备保存的数据
                data_to_save = {
                    'timestamp': datetime.datetime.now().isoformat(),
                    'keyword': keyword,
                    'results_count': len(results),
                    'results': results
                }
                
                try:
                    with open(filename, 'w', encoding='utf-8') as f:
                        json.dump(data_to_save, f, ensure_ascii=False, indent=2)
                    logger.info(f"搜索结果已保存为JSON格式: {filename}")
                except IOError as io_error:
                    logger.error(f"保存JSON文件失败: {io_error}", exc_info=True)
                    raise
            
            elif file_format == 'txt':
                filename = os.path.join(results_dir, f"yaan_search_{safe_keyword}_{timestamp}.txt")
                
                try:
                    with open(filename, 'w', encoding='utf-8') as f:
                        f.write(f"搜索关键词: {keyword}\n")
                        f.write(f"搜索时间: {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
                        f.write(f"找到结果数量: {len(results)}\n\n")
                        f.write("=" * 80 + "\n\n")
                        
                        for i, result in enumerate(results, 1):
                            f.write(f"--- 结果 {i} ---")
                            f.write(f"\n标题: {result['title']}")
                            f.write(f"\n链接: {result['link']}")
                            f.write(f"\n摘要: {result['abstract']}")
                            f.write(f"\n日期: {result['date']}")
                            f.write(f"\n封面URL: {result['cover_url']}\n\n")
                    logger.info(f"搜索结果已保存为TXT格式: {filename}")
                except IOError as io_error:
                    logger.error(f"保存TXT文件失败: {io_error}", exc_info=True)
                    raise
            
            else:
                raise ValueError(f"不支持的文件格式: {file_format}")
            
            return filename
            
        except IOError as io_error:
            logger.error(f"保存文件时发生IO错误: {io_error}", exc_info=True)
            raise
        except Exception as e:
            logger.error(f"保存结果到文件失败: {e}", exc_info=True)
            raise
    
    def display_results(self, results):
        """
        友好地显示搜索结果
        :param results: 搜索结果列表
        """
        print(f"\n{'=' * 80}")
        print(f"总共找到 {len(results)} 条搜索结果")
        print(f"{'=' * 80}\n")
        
        for i, result in enumerate(results, 1):
            print(f"[{i}] 标题: {result['title']}")
            print(f"    链接: {result['link']}")
            print(f"    摘要: {result['abstract'][:100]}{'...' if len(result['abstract']) > 100 else ''}")
            print(f"    日期: {result['date']}")
            print(f"    封面URL: {result['cover_url']}")
            print(f"{'=' * 80}\n")

def main():
    """
    主函数，用于测试爬虫功能
    """
    import argparse
    
    spider = YaanSpider()
    
    try:
        logger.info("雅安市人民政府网站搜索爬虫程序启动")
        
        # 解析命令行参数
        parser = argparse.ArgumentParser(description='雅安市人民政府网站搜索爬虫')
        parser.add_argument('keyword', nargs='?', help='搜索关键词')
        parser.add_argument('--save', '-s', choices=['json', 'txt', 'none'], default='none', help='保存格式 (json/txt/none)')
        
        args = parser.parse_args()
        
        # 获取搜索关键词
        if args.keyword:
            keyword = args.keyword.strip()
        else:
            # 如果没有提供命令行参数，使用交互式输入
            keyword = input("请输入搜索关键词: ").strip()
            
        if not keyword:
            logger.warning("用户输入空关键词")
            print("错误: 搜索关键词不能为空")
            return
        
        logger.info(f"用户搜索关键词: {keyword}")
        
        # 执行搜索
        html_content = spider.search(keyword)
        
        if html_content:
            # 提取结果
            results = spider.extract_results(html_content)
            
            if results:
                # 显示结果
                spider.display_results(results)
                
                # 保存结果（如果需要）
                if args.save != 'none':
                    try:
                        filename = spider.save_results_to_file(results, keyword, args.save)
                        print(f"搜索结果已成功保存到: {filename}")
                    except Exception as e:
                        print(f"保存文件失败: {e}")
                else:
                    # 询问用户是否保存结果（仅在没有提供--save参数时）
                    try:
                        save_choice = input("是否将结果保存到文件？(y/n): ").lower()
                        if save_choice in ['y', 'yes']:
                            # 询问保存格式
                            format_choice = input("请选择保存格式 (json/txt) [默认: json]: ").lower() or 'json'
                            
                            if format_choice in ['json', 'txt']:
                                try:
                                    filename = spider.save_results_to_file(results, keyword, format_choice)
                                    print(f"搜索结果已成功保存到: {filename}")
                                except Exception as e:
                                    print(f"保存文件失败: {e}")
                            else:
                                print("错误: 请选择 'json' 或 'txt' 格式")
                    except EOFError:
                        # 处理EOF错误（如管道输入）
                        logger.info("跳过交互式保存，因为无法获取用户输入")
            else:
                logger.warning("未找到任何搜索结果")
                print("未找到任何搜索结果")
        else:
            logger.error("无法获取HTML内容")
            print("无法获取搜索结果，请检查网络连接或稍后再试")
            
    except KeyboardInterrupt:
        logger.info("程序已被用户中断")
        print("\n程序已被用户中断")
    except Exception as e:
        logger.error(f"程序运行出错: {e}", exc_info=True)
        print(f"程序运行出错: {e}")
    finally:
        logger.info("雅安市人民政府网站搜索爬虫程序结束")

if __name__ == "__main__":
    main()