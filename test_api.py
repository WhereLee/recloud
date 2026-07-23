"""
Recloud API 全面测试脚本
测试维度：安全性、效率、业务完整性
"""
import requests
import json
import time

BASE = 'http://localhost:8081'
results = []

def test(name, method, url, headers=None, json_data=None, expected_code=None):
    """执行测试并记录结果"""
    try:
        if method == 'GET':
            resp = requests.get(url, headers=headers)
        elif method == 'POST':
            resp = requests.post(url, headers=headers, json=json_data)
        elif method == 'PUT':
            resp = requests.put(url, headers=headers, json=json_data)
        elif method == 'DELETE':
            resp = requests.delete(url, headers=headers)
        
        data = resp.json()
        code = data.get('code', resp.status_code)
        status = '[PASS]' if (expected_code is None or code == expected_code) else '[FAIL]'
        results.append({
            'name': name,
            'status': status,
            'code': code,
            'msg': data.get('msg', '')[:50]
        })
        return data
    except Exception as e:
        results.append({'name': name, 'status': '[FAIL]', 'code': 'ERR', 'msg': str(e)[:50]})
        return None

print("=" * 60)
print("  Recloud API 全面测试")
print("=" * 60)

# ==================== 1. 认证模块 ====================
print("\n【1. 认证模块】")

reg_data = None
test_username = None

# 1.1 注册
ts = int(time.time())
reg_data = test("1.1 注册新用户", "POST", f"{BASE}/auth/register",
    json_data={'username': f'test_{ts}', 'nickname': '测试用户', 'password': 'Abc12345'},
    expected_code=200)

access_token = None
refresh_token = None
if reg_data and reg_data['code'] == 200:
    access_token = reg_data['data']['accessToken']
    refresh_token = reg_data['data']['refreshToken']
    test_username = reg_data['data']['username']

# 1.2 重复注册
test("1.2 重复注册(应失败)", "POST", f"{BASE}/auth/register",
    json_data={'username': test_username, 'nickname': '测试', 'password': 'Abc12345'},
    expected_code=1003)

# 1.3 弱密码注册
test("1.3 弱密码注册(应失败)", "POST", f"{BASE}/auth/register",
    json_data={'username': f'weak_{ts}', 'nickname': '弱密码', 'password': '123'},
    expected_code=400)

# 1.4 登录
login_data = test("1.4 登录", "POST", f"{BASE}/auth/login",
    json_data={'username': test_username, 'password': 'Abc12345'},
    expected_code=200)
if login_data and login_data['code'] == 200:
    access_token = login_data['data']['accessToken']

# 1.5 错误密码登录
test("1.5 错误密码登录(应失败)", "POST", f"{BASE}/auth/login",
    json_data={'username': test_username, 'password': 'WrongPass1'},
    expected_code=1001)

# 1.6 未认证访问受保护接口
test("1.6 未认证访问(应401)", "GET", f"{BASE}/api/users/me",
    expected_code=401)

# 1.7 Token 刷新
if refresh_token:
    refresh_data = test("1.7 Token刷新", "POST", f"{BASE}/auth/refresh",
        json_data={'refreshToken': refresh_token},
        expected_code=200)
    if refresh_data and refresh_data['code'] == 200:
        access_token = refresh_data['data']['accessToken']
        refresh_token = refresh_data['data']['refreshToken']

auth_headers = {'Authorization': f'Bearer {access_token}'} if access_token else {}

# ==================== 2. 用户模块 ====================
print("\n【2. 用户模块】")

# 2.1 获取当前用户
test("2.1 获取当前用户", "GET", f"{BASE}/api/users/me",
    headers=auth_headers, expected_code=200)

# 2.2 修改昵称
test("2.2 修改昵称", "PUT", f"{BASE}/api/users/me/nickname?nickname=新昵称",
    headers=auth_headers, expected_code=200)

# ==================== 3. 小说模块 ====================
print("\n【3. 小说模块】")

chapter_id = None

# 3.1 获取小说列表（公开接口）
novels_data = test("3.1 小说列表(公开)", "GET", f"{BASE}/api/novels",
    expected_code=200)

# 3.2 获取小说详情
if novels_data and novels_data.get('data'):
    novel_id = novels_data['data'][0]['id']
    test("3.2 小说详情", "GET", f"{BASE}/api/novels/{novel_id}",
        expected_code=200)

    # 3.3 获取章节列表
    detail = test("3.3 章节列表", "GET", f"{BASE}/api/novels/{novel_id}",
        expected_code=200)
    
    if detail and detail.get('data', {}).get('chapters'):
        chapter_id = detail['data']['chapters'][0]['id']
        
        # 3.4 章节内容
        test("3.4 章节内容", "GET", f"{BASE}/api/chapters/{chapter_id}",
            expected_code=200)

# ==================== 4. 批注模块 ====================
print("\n【4. 批注模块】")

ann_data = None

# 4.1 创建批注
if chapter_id and access_token:
    ann_data = test("4.1 创建批注", "POST", f"{BASE}/api/annotations",
        headers=auth_headers,
        json_data={'chapterId': chapter_id, 'anchorStart': 0, 'anchorEnd': 10,
                   'selectedText': '测试选文', 'content': '测试批注内容', 'type': 0},
        expected_code=200)

# 4.2 查询批注列表
if chapter_id:
    test("4.2 查询批注列表", "GET", f"{BASE}/api/annotations?chapterId={chapter_id}",
        headers=auth_headers, expected_code=200)

# 4.3 重复创建（幂等性测试）
if chapter_id and access_token:
    test("4.3 重复创建(幂等)", "POST", f"{BASE}/api/annotations",
        headers=auth_headers,
        json_data={'chapterId': chapter_id, 'anchorStart': 0, 'anchorEnd': 10,
                   'selectedText': '测试选文', 'content': '重复批注', 'type': 0},
        expected_code=200)

# ==================== 5. 点赞模块 ====================
print("\n【5. 点赞模块】")

if ann_data and ann_data.get('data'):
    ann_id = ann_data['data']['id']
    
    # 5.1 点赞
    test("5.1 点赞", "POST", f"{BASE}/api/annotations/{ann_id}/like",
        headers=auth_headers, expected_code=200)
    
    # 5.2 重复点赞（取消）
    test("5.2 重复点赞(取消)", "POST", f"{BASE}/api/annotations/{ann_id}/like",
        headers=auth_headers, expected_code=200)
    
    # 5.3 查询点赞状态
    test("5.3 查询点赞状态", "GET", f"{BASE}/api/annotations/{ann_id}/like-status",
        headers=auth_headers, expected_code=200)

# ==================== 6. 评论模块 ====================
print("\n【6. 评论模块】")

comment_data = None

if ann_data and ann_data.get('data'):
    ann_id = ann_data['data']['id']
    
    # 6.1 创建评论
    comment_data = test("6.1 创建评论", "POST", f"{BASE}/api/comments",
        headers=auth_headers,
        json_data={'annotationId': ann_id, 'content': '测试评论内容'},
        expected_code=200)
    
    # 6.2 查询评论列表
    test("6.2 查询评论列表", "GET", f"{BASE}/api/comments?annotationId={ann_id}",
        headers=auth_headers, expected_code=200)
    
    # 6.3 回复评论
    if comment_data and comment_data.get('data'):
        comment_id = comment_data['data']['id']
        test("6.3 回复评论", "POST", f"{BASE}/api/comments",
            headers=auth_headers,
            json_data={'annotationId': ann_id, 'replyToId': comment_id, 'content': '回复内容'},
            expected_code=200)

# ==================== 7. 安全性测试 ====================
print("\n【7. 安全性测试】")

# 7.1 SQL 注入尝试
test("7.1 SQL注入(用户名)", "POST", f"{BASE}/auth/login",
    json_data={"username": "admin' OR '1'='1", "password": "test"},
    expected_code=1001)

# 7.2 XSS 尝试
test("7.2 XSS尝试(批注内容)", "POST", f"{BASE}/api/annotations",
    headers=auth_headers,
    json_data={'chapterId': 1, 'anchorStart': 0, 'anchorEnd': 5,
               'selectedText': 'test', 'content': '<script>alert(1)</script>', 'type': 0},
    expected_code=200)  # 应该被 XSS 过滤器处理

# 7.3 无效 Token
test("7.3 无效Token", "GET", f"{BASE}/api/users/me",
    headers={'Authorization': 'Bearer invalid_token_here'},
    expected_code=401)

# ==================== 8. 管理接口 ====================
print("\n【8. 管理接口】")

# 8.1 普通用户访问管理接口
test("8.1 普通用户访问管理接口(应403)", "GET", f"{BASE}/admin/users",
    headers=auth_headers, expected_code=403)

# ==================== 9. 监控接口 ====================
print("\n【9. 监控接口】")

test("9.1 Actuator Health", "GET", f"{BASE}/actuator/health",
    expected_code=200)

test("9.2 Actuator Metrics", "GET", f"{BASE}/actuator/metrics",
    expected_code=200)

test("9.3 HTTP请求指标", "GET", f"{BASE}/actuator/metrics/http.server.requests",
    expected_code=200)

test("9.4 SQL执行指标", "GET", f"{BASE}/actuator/metrics/mybatis.sql.execution",
    expected_code=200)

test("9.5 业务指标-批注创建", "GET", f"{BASE}/actuator/metrics/recloud.annotation.created",
    expected_code=200)

# ==================== 10. 登出 ====================
print("\n【10. 登出】")

if access_token and refresh_token:
    test("10.1 登出", "POST", f"{BASE}/auth/logout",
        headers={**auth_headers, 'X-Refresh-Token': refresh_token},
        expected_code=200)
    
    test("10.2 登出后访问(应401)", "GET", f"{BASE}/api/users/me",
        headers=auth_headers, expected_code=401)

# ==================== 输出结果 ====================
print("\n" + "=" * 60)
print("  测试结果汇总")
print("=" * 60)

passed = sum(1 for r in results if r['status'] == '[PASS]')
failed = sum(1 for r in results if r['status'] == '[FAIL]')

for r in results:
    print(f"  {r['status']} {r['name']:<30} code={r['code']}")

print(f"\n  通过: {passed}/{len(results)}  失败: {failed}/{len(results)}")
print("=" * 60)
