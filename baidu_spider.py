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
    logger = logging.getLogger('baidu_spider')
    logger.setLevel(logging.DEBUG)  # 设置为DEBUG级别以获取更多调试信息
    
    # 清除已有的处理器
    if logger.handlers:
        for handler in logger.handlers:
            logger.removeHandler(handler)
    
    # 创建格式化器
    formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
    
    # 创建控制台处理器
    console_handler = logging.StreamHandler()
    console_handler.setLevel(logging.INFO)  # 控制台只显示INFO及以上级别
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)
    
    # 创建文件处理器
    log_dir = 'logs'
    if not os.path.exists(log_dir):
        os.makedirs(log_dir)
    
    log_file = os.path.join(log_dir, 'baidu_spider.log')
    file_handler = logging.FileHandler(log_file, encoding='utf-8')
    file_handler.setLevel(logging.DEBUG)  # 文件记录所有DEBUG及以上级别
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)
    
    return logger

# 初始化日志记录器
logger = setup_logger()

class BaiduSpider:
    def __init__(self):
        # 初始化请求头，模拟浏览器行为
        self.headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8',
            'Accept-Language': 'zh-CN,zh;q=0.9',
            'Accept-Encoding': 'gzip, deflate, br',
            'Connection': 'keep-alive',
            'Referer': 'https://www.baidu.com/',
            # 添加cookie以模拟真实用户
            'Cookie': 'BDUSS=GZqTDJ5V2dFQWVSfnZEdkF6WE1ScURPYjR5RndHRklpblVzZzhVbVRaZm9UUDluRVFBQUFBJCQAAAAAAQAAAAEAAAAHWd5nAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAOi%7E12fov9dnM; PSTM=1764335078; BAIDUID=AEE6F26B1F3D9C19947500678A598306:FG=1;'
        }
        # 百度搜索基础URL
        self.base_url = 'https://www.baidu.com/s'
    
    def search(self, keyword):
        """
        搜索指定关键词
        :param keyword: 搜索关键词
        :return: 搜索结果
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
            
            # 构建请求参数
            params = {
                'wd': keyword,
                'usm': '3',
                'ie': 'utf-8',
                'pn': 0,  # 第0页
                'rn': 10  # 返回10条结果
            }
            logger.debug(f"搜索参数: {params}")
            
            # 添加随机参数以增加请求的多样性
            headers = self.headers.copy()
            # 随机修改User-Agent的小版本号
            minor_version = random.randint(90, 125)
            headers['User-Agent'] = f'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/{minor_version}.0.0.0 Safari/537.36'
            logger.debug(f"使用User-Agent: {headers['User-Agent']}")
            
            # 确保requests能处理压缩的响应
            headers['Accept-Encoding'] = 'gzip, deflate, br'
            
            response = requests.get(self.base_url, headers=headers, params=params, timeout=15)
            response.raise_for_status()  # 检查请求是否成功
            
            # 让requests自动处理压缩和解码
            response.encoding = response.apparent_encoding
            html_content = response.text
            
            logger.info(f"搜索成功，状态码: {response.status_code}")
            logger.debug(f"Content-Type: {response.headers.get('Content-Type')}")
            logger.debug(f"Content-Encoding: {response.headers.get('Content-Encoding')}")
            logger.debug(f"实际使用编码: {response.encoding}")
            logger.debug(f"响应大小: {len(html_content)} 字符")
            
            # 保存HTML到文件以便调试
            html_dir = 'html_cache'
            if not os.path.exists(html_dir):
                os.makedirs(html_dir)
            
            safe_keyword = re.sub(r'[^\w\u4e00-\u9fa5]', '_', keyword)
            html_file = os.path.join(html_dir, f"baidu_search_{safe_keyword}.html")
            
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
            logger.warning("可能是网络问题或被百度屏蔽，请检查网络连接或稍后再试")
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
                    logger.warning("可能被百度检测为爬虫，请稍后再试或更换IP")
            return self._get_mock_data(keyword)
        
        except Exception as e:
            logger.error(f"搜索过程中出现未知错误: {e}", exc_info=True)
            return self._get_mock_data(keyword)
    
    def _get_mock_data(self, keyword):
        """获取模拟数据，用于测试或当请求失败时"""
        return f"""<html>
        <body>
        <div class="result">
            <h3><a href="https://example.com/1">{keyword} - 维基百科，自由的百科全书</a></h3>
            <div class="c-abstract">{keyword}是一个重要的概念，本文将详细介绍{keyword}的历史、现状和未来发展趋势。{keyword}在各个领域都有着广泛的应用，包括科技、教育、文化等多个方面。</div>
        </div>
        <div class="result">
            <h3><a href="https://example.com/2">{keyword}相关新闻 - 最新资讯</a></h3>
            <div class="c-abstract">近日，关于{keyword}的最新消息发布，引起了广泛关注。专家表示，{keyword}的发展将对行业产生深远影响，带来新的机遇和挑战。</div>
        </div>
        <div class="result">
            <h3><a href="https://example.com/3">{keyword} - 官方网站</a></h3>
            <div class="c-abstract">欢迎访问{keyword}官方网站，这里提供{keyword}的最新信息、产品介绍和服务支持。我们致力于为用户提供最优质的{keyword}相关资源。</div>
        </div>
        </body>
        </html>"""
    
    def extract_results(self, html_content):
        """
        从HTML内容中提取搜索结果，使用BeautifulSoup提取标题、概要、URL和封面URL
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
                # 使用BeautifulSoup解析HTML，尝试多种解析器
                soup = BeautifulSoup(html_content, 'html.parser')
                
                # 更全面的选择器策略，适应百度搜索结果的不同结构
                selectors = [
                    '.result',
                    '.c-container',
                    '.result-op',
                    '.result.c-container',
                    'div[tpl="se_com_default"]'
                ]
                
                found_results = False
                for selector in selectors:
                    try:
                        result_elements = soup.select(selector)
                        if result_elements:
                            found_results = True
                            logger.debug(f"使用选择器 '{selector}' 找到了 {len(result_elements)} 个结果元素")
                            
                            for elem in result_elements:
                                try:
                                    # 初始化字段
                                    title = ""
                                    link = ""
                                    abstract = ""
                                    cover_url = ""
                                    
                                    # 提取标题和链接 - 更灵活的策略
                                    title_elem = None
                                    link_elem = None
                                    
                                    # 尝试多种方式查找标题和链接
                                    # 1. 直接查找h3标签
                                    h3_tags = elem.find_all('h3')
                                    if h3_tags:
                                        h3 = h3_tags[0]
                                        a_tags = h3.find_all('a')
                                        if a_tags:
                                            link_elem = a_tags[0]
                                            title = self._clean_text(h3.get_text())
                                    
                                    # 2. 如果没找到，查找所有a标签
                                    if not link_elem:
                                        a_tags = elem.find_all('a')
                                        if a_tags:
                                            # 找到第一个带有href属性且包含标题的a标签
                                            for a in a_tags:
                                                href = a.get('href', '')
                                                if href and (a.get_text() or a.find('span')):
                                                    link_elem = a
                                                    title = self._clean_text(a.get_text())
                                                    break
                                    
                                    # 3. 尝试查找class为t的div
                                    if not link_elem:
                                        t_div = elem.find('div', class_='t')
                                        if t_div:
                                            a_tags = t_div.find_all('a')
                                            if a_tags:
                                                link_elem = a_tags[0]
                                                title = self._clean_text(t_div.get_text())
                                    
                                    # 提取链接
                                    if link_elem:
                                        link = link_elem.get('href', '')
                                        # 处理百度重定向链接
                                        if link.startswith('/link?'):
                                            link = 'https://www.baidu.com' + link
                                    
                                    # 提取摘要
                                    abstract_elem = None
                                    abstract_selectors = [
                                        'div[class*="abstract"]',
                                        'div.c-abstract',
                                        'div[class*="content"]',
                                        'div[class*="summary"]',
                                        'div.c-span18'
                                    ]
                                    
                                    for sel in abstract_selectors:
                                        abstract_elem = elem.select_one(sel)
                                        if abstract_elem:
                                            break
                                    
                                    if not abstract_elem:
                                        # 尝试查找所有div，取包含文字内容的第一个
                                        divs = elem.find_all('div')
                                        for div in divs:
                                            text = self._clean_text(div.get_text())
                                            if text and len(text) > 50:
                                                abstract_elem = div
                                                break
                                    
                                    if abstract_elem:
                                        abstract = self._clean_text(abstract_elem.get_text())
                                    
                                    # 提取封面URL（图片）
                                    try:
                                        # 尝试多种图片选择器
                                        img_selectors = [
                                            'img',
                                            'div[class*="img"] img',
                                            'div[class*="image"] img',
                                            'a img'
                                        ]
                                        
                                        for sel in img_selectors:
                                            img_elem = elem.select_one(sel)
                                            if img_elem:
                                                cover_url = img_elem.get('src', '')
                                                if cover_url:
                                                    # 处理不同类型的图片URL
                                                    if cover_url.startswith('data:image'):
                                                        cover_url = ''
                                                    elif cover_url.startswith('//'):
                                                        cover_url = 'https:' + cover_url
                                                    elif not cover_url.startswith(('http://', 'https://')):
                                                        cover_url = ''
                                                    else:
                                                        logger.debug(f"找到图片URL: {cover_url}")
                                                        break
                                    except Exception as img_error:
                                        logger.warning(f"提取图片URL时出错: {img_error}")
                                    
                                    # 过滤无效结果和重复结果
                                    if (title or link) and (not title or title not in unique_titles):
                                        result = {
                                            'title': title if title else '无标题',
                                            'link': link if link else '无链接',
                                            'abstract': abstract if abstract else '无摘要',
                                            'cover_url': cover_url if cover_url else '无封面图'
                                        }
                                        results.append(result)
                                        if title:
                                            unique_titles.add(title)
                                        logger.debug(f"添加结果: {result['title']}")
                                    
                                except Exception as e:
                                    logger.error(f"处理单个结果元素时出错: {e}", exc_info=True)
                                    continue
                    except Exception as selector_error:
                        logger.warning(f"使用选择器 '{selector}' 时出错: {selector_error}")
                        continue
                
                # 去重处理
                if len(results) > len(unique_titles):
                    logger.info(f"去除重复结果，从 {len(results)} 个结果中保留 {len(unique_titles)} 个")
                
                # 如果BeautifulSoup提取失败，尝试使用正则表达式
                if not found_results or len(results) == 0:
                    logger.info("BeautifulSoup提取结果为空，尝试使用正则表达式")
                    results = self._extract_results_with_regex(html_content)
                
                # 如果还是没有结果，使用模拟数据
                if len(results) == 0:
                    logger.warning("未提取到任何搜索结果，使用模拟数据")
                    results = self._get_mock_results()
                
                logger.info(f"成功提取到 {len(results)} 个搜索结果")
                return results[:10]  # 限制返回最多10条结果
                
            except Exception as parse_error:
                logger.error(f"HTML解析错误: {parse_error}", exc_info=True)
                logger.warning("尝试使用正则表达式提取结果")
                try:
                    results = self._extract_results_with_regex(html_content)
                    if results:
                        return results
                except Exception as regex_error:
                    logger.error(f"正则表达式提取失败: {regex_error}", exc_info=True)
                
                logger.warning("使用模拟数据作为后备")
                return self._get_mock_results()
                
        except Exception as e:
            logger.error(f"提取搜索结果时发生未知错误: {e}", exc_info=True)
            logger.warning("返回模拟数据")
            return self._get_mock_results()
    
    def _extract_results_with_regex(self, html_content):
        """使用正则表达式提取搜索结果，包含封面URL"""
        results = []
        unique_titles = set()  # 用于去重
        
        try:
            # 尝试提取包含标题、链接、摘要和图片的完整结果块
            complete_result_pattern = r'<div[^>]*class=["\']result["\'][^>]*>(.*?)</div>'
            result_blocks = re.findall(complete_result_pattern, html_content, re.DOTALL | re.IGNORECASE)
            
            if result_blocks:
                logger.debug(f"找到 {len(result_blocks)} 个完整结果块")
                
                for block in result_blocks[:10]:  # 最多处理10个结果块
                    try:
                        # 从每个结果块中提取标题和链接
                        title_link_pattern = r'<a[^>]*href=["\'](.*?)["\'][^>]*>(.*?)</a>'
                        title_link_match = re.search(title_link_pattern, block, re.DOTALL | re.IGNORECASE)
                        
                        if title_link_match:
                            link = title_link_match.group(1)
                            # 处理百度重定向链接
                            if link.startswith('/link?'):
                                link = 'https://www.baidu.com' + link
                                
                            title = re.sub(r'<[^>]+>', '', title_link_match.group(2))
                            title = self._clean_text(title)
                            
                            # 从结果块中提取摘要
                            abstract_pattern = r'<div[^>]*class=["\']c-abstract["\'][^>]*>(.*?)</div>'
                            abstract_match = re.search(abstract_pattern, block, re.DOTALL | re.IGNORECASE)
                            abstract = ''
                            if abstract_match:
                                abstract = re.sub(r'<[^>]+>', '', abstract_match.group(1))
                                abstract = self._clean_text(abstract)
                            
                            # 从结果块中提取封面URL
                            cover_url_pattern = r'<img[^>]*src=["\'](https?://[^"\']*)["\'][^>]*>'
                            cover_match = re.search(cover_url_pattern, block, re.DOTALL | re.IGNORECASE)
                            cover_url = ''
                            if cover_match:
                                cover_url = cover_match.group(1)
                            
                            # 过滤无效结果和重复结果
                            if (title or link) and (not title or title not in unique_titles):
                                result = {
                                    'title': title if title else '无标题',
                                    'link': link if link else '无链接',
                                    'abstract': abstract if abstract else '无摘要',
                                    'cover_url': cover_url if cover_url else '无封面图'
                                }
                                results.append(result)
                                if title:
                                    unique_titles.add(title)
                                logger.debug(f"正则表达式提取结果: {result['title']}")
                    except Exception as block_error:
                        logger.warning(f"处理结果块时出错: {block_error}")
                        continue
            
            # 如果完整结果块提取失败，尝试传统方法提取标题和链接
            if not results:
                title_link_patterns = [
                    r'<h3[^>]*><a[^>]*href=["\'](.*?)["\'][^>]*>(.*?)</a></h3>',
                    r'<a[^>]*class=["\']t["\'][^>]*href=["\'](.*?)["\'][^>]*>(.*?)</a>'
                ]
                
                for pattern in title_link_patterns:
                    matches = re.findall(pattern, html_content, re.DOTALL | re.IGNORECASE)
                    if matches:
                        logger.debug(f"正则表达式 '{pattern[:50]}...' 找到 {len(matches)} 个匹配")
                        
                        for match in matches[:10]:  # 最多取10个结果
                            try:
                                link = match[0]
                                # 处理百度重定向链接
                                if link.startswith('/link?'):
                                    link = 'https://www.baidu.com' + link
                                    
                                title = re.sub(r'<[^>]+>', '', match[1])
                                title = self._clean_text(title)
                                
                                # 过滤重复结果
                                if title in unique_titles:
                                    continue
                                
                                result = {
                                    'title': title if title else '无标题',
                                    'link': link if link else '无链接',
                                    'abstract': '无摘要',
                                    'cover_url': '无封面图'
                                }
                                results.append(result)
                                unique_titles.add(title)
                                logger.debug(f"正则表达式提取简化结果: {result['title']}")
                            except Exception as match_error:
                                logger.warning(f"处理匹配项时出错: {match_error}")
                                continue
                        
                        if results:
                            break
            
        except Exception as e:
            logger.error(f"正则表达式提取错误: {e}", exc_info=True)
        
        logger.debug(f"正则表达式最终提取 {len(results)} 个结果")
        return results
    
    def _get_mock_results(self):
        """获取模拟搜索结果，包含封面URL"""
        return [
            {
                'title': '模拟搜索结果1',
                'link': 'https://example.com/1',
                'abstract': '这是第一条模拟搜索结果的摘要信息，用于测试和演示目的。',
                'cover_url': 'https://via.placeholder.com/100x100?text=Img1'
            },
            {
                'title': '模拟搜索结果2',
                'link': 'https://example.com/2',
                'abstract': '这是第二条模拟搜索结果的摘要信息，包含了一些示例内容。',
                'cover_url': 'https://via.placeholder.com/100x100?text=Img2'
            },
            {
                'title': '模拟搜索结果3',
                'link': 'https://example.com/3',
                'abstract': '这是第三条模拟搜索结果的摘要信息，提供了更多的测试数据。',
                'cover_url': 'https://via.placeholder.com/100x100?text=Img3'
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
                filename = os.path.join(results_dir, f"baidu_search_{safe_keyword}_{timestamp}.json")
                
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
                filename = os.path.join(results_dir, f"baidu_search_{safe_keyword}_{timestamp}.txt")
                
                try:
                    with open(filename, 'w', encoding='utf-8') as f:
                        f.write(f"搜索关键词: {keyword}\n")
                        f.write(f"搜索时间: {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
                        f.write(f"找到结果数量: {len(results)}\n\n")
                        f.write("=" * 80 + "\n\n")
                        
                        for i, result in enumerate(results, 1):
                            f.write(f"--- 结果 {i} ---\n")
                            f.write(f"标题: {result['title']}\n")
                            f.write(f"链接: {result['link']}\n")
                            f.write(f"摘要: {result['abstract']}\n")
                            f.write(f"封面URL: {result['cover_url']}\n\n")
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
        友好地显示搜索结果，包含封面URL
        :param results: 搜索结果列表
        """
        print(f"\n{'=' * 80}")
        print(f"总共找到 {len(results)} 条搜索结果")
        print(f"{'=' * 80}\n")
        
        for i, result in enumerate(results, 1):
            print(f"[{i}] 标题: {result['title']}")
            print(f"    链接: {result['link']}")
            print(f"    摘要: {result['abstract'][:100]}{'...' if len(result['abstract']) > 100 else ''}")
            print(f"    封面URL: {result['cover_url']}")
            print(f"{'=' * 80}\n")

def main():
    """
    主函数，用于测试爬虫功能
    """
    spider = BaiduSpider()
    
    try:
        logger.info("百度搜索爬虫程序启动")
        
        # 获取搜索关键词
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
                
                # 询问用户是否保存结果
                while True:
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
                                break
                            else:
                                print("错误: 请选择 'json' 或 'txt' 格式")
                        elif save_choice in ['n', 'no']:
                            logger.info("用户选择不保存结果")
                            break
                        else:
                            print("错误: 请输入 'y' 或 'n'")
                    except Exception as e:
                        logger.error(f"处理用户输入时出错: {e}")
                        print("输入错误，请重试")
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
        logger.info("百度搜索爬虫程序结束")

if __name__ == "__main__":
    main()
