# XtalFlow Web Demo

XtalFlow 的公开、纯浏览器演示站。它使用合成会议数据与确定性 Mock，在不连接
FastAPI、飞书或真实实验设备的前提下，演示“会议证据 → 专家审批 → 模拟执行 →
结果回流 → 知识沉淀”的完整闭环。

## Prerequisites

- Node.js `>=22.13.0`

## 本地开发

```bash
npm install
npm run dev
npm run build
```

## 常用命令

- `npm run dev`：启动开发服务器
- `npm run build`：生成生产构建
- `npm test`：构建并验证服务端首屏与完整演示状态机
- `npm run lint`：运行静态检查

## 边界

公开站点不上传或保存数据，不调用仓库根目录中的 FastAPI 接口，也不控制任何真实
实验设备。原有完整后端原型仍按根目录 README 的方式运行。
