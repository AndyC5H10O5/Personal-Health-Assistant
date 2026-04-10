# 会话指令使用说明

本项目已支持本地会话保存与切换，会话数据统一保存在当前目录 `session` 下。

## 指令列表

- `/new [label]`
  - 创建并切换到新会话。
  - 示例: `/new 饮食优化`
  - 不填 `label` 时会自动生成默认标签。

- `/list`
  - 列出全部会话，按最近活跃时间倒序。
  - 列格式:
    - 当前标记: `*` 表示当前会话
    - 编号: 用于快速切换
    - 标签
    - 最近活跃
    - 消息数(条)
    - 会话ID短串

- `/switch <index_or_prefix>`
  - 切换会话，支持两种方式:
    - 编号: `/switch 2`
    - 会话ID前缀: `/switch a1b2`
  - 若前缀匹配多个会话，会提示候选并引导使用编号。

- `/delete <index_or_prefix>`
  - 删除指定会话，支持编号或会话ID前缀。
  - 示例: `/delete 2`
  - 如果删除的是当前会话，程序会自动切换到最近活跃会话；若已无会话则自动创建 `initial`。

- `/help`
  - 查看会话命令帮助。

## 会话文件结构

- `session/index.json`
  - 存储会话索引与元数据（id、label、created_at、last_active、message_count）。

- `session/<session_id>.json`
  - 存储该会话完整消息历史（与程序 `messages` 结构一致）。

## 常见问题

- 删除某个 `<session_id>.json` 后会怎样?
  - 会话切换到该 ID 时会视为无历史消息。

- 删除 `index.json` 后会怎样?
  - 程序会在后续运行中重新建立索引，已有会话文件不会自动重建标签信息。
