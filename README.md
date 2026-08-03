# XtalFlow 原型

XtalFlow 将研发会议转换为有证据、可审批、可执行、可追溯的实验决策包。本原型使用虚构会议数据和确定性的晶泰 Mock，不控制任何真实实验设备。

## 直接查看演示

无需安装或运行：[打开 XtalFlow 公开演示](https://raw.githack.com/yangrl3010-tech/XtalFlow/main/docs/index.html)。

公开演示位于 `web-demo/`，完全在浏览器内运行，不上传或保存数据。下面的
FastAPI 与 Docker 运行方式继续保留，用于查看后端接口、权限与幂等逻辑。

## 本地运行

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/uvicorn app.main:app --reload
```

打开 <http://localhost:8000>，按页面按钮依次完成：

1. 生成实验决策包；
2. 模拟专家补全并裁决；
3. 提交审查并批准；
4. 提交实验并推进 Mock；
5. 查看结果和知识卡。

API 文档位于 <http://localhost:8000/docs>。

页面会自动携带本地演示身份。直接调用受保护 API 时需要设置
`X-Demo-User`，可用演示用户包括 `viewer_001`、`owner_001`、
`expert_001`、`lab_001` 和 `demo_admin`。

## 测试

```bash
.venv/bin/python -m unittest discover -s tests -v
```

## Docker

```bash
docker compose up --build
```

完整比赛与实施方案见 [XtalFlow_完整实施方案.md](XtalFlow_完整实施方案.md)。

## 原型边界

- 当前数据、幂等记录和演示身份保存在单进程内存中，服务重启后清空。
- `X-Demo-User` 只用于证明角色门禁，生产接入必须替换为飞书身份鉴权。
- 实验适配器为确定性 Mock，不连接或控制任何真实实验设备。
