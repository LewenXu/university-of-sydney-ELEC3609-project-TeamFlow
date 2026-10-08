# Assignment 1 实现与验收记录

核验日期：2026-10-08。依据是小组提交的 `ELEC3609 Assignment 1 (2).pdf`（39 页设计报告）中的 28 项 FR、数据模型、完整性规则和线框交互，另参考 `asm2.pdf` 的 Assignment 2 评分项。

Assignment 1 文件是小组设计报告，并非教师发布的 Assignment 1 rubric。本记录说明实现与该设计的对应关系，不能证明报告本身或最终提交一定满分。视频、面试和真实成员贡献、分支、PR、review 历史还需按课程要求完成。

## 28 项功能对应

表中的 core 路径为 `backend/backend/core`，admin 路径为 `backend/backend/administration_panel`。验收测试同时检查成功、权限/输入失败，以及失败后的记录状态。

| 需求 | 当前实现与验收重点 | 主要证据 |
| --- | --- | --- |
| FR-PUB-01 | 首页显示全部 ACTIVE 球队，不再限制前 4 支。 | core/views.py；test_srs_requirements.py |
| FR-PUB-02 | 搜索去首尾空格，对 local_name、team_name、description 不区分大小写匹配；空串返回全部 ACTIVE。 | core/views.py；后端验收测试 |
| FR-PUB-03 | ACTIVE 详情包含球队、经理、完整球员名单、五个首发位置及所有无 slot 球员的候补信息；非 ACTIVE 详情 404。 | core/serializers.py；TeamDetail.jsx；后端验收测试 |
| FR-AUTH-01 | 注册必填姓名、唯一用户名/邮箱、确认密码；密码最少 8 位，检查常见、纯数字和与用户属性相似的密码。 | core/serializers.py；认证和浏览器测试 |
| FR-AUTH-02 | 用户名、邮箱、legacy manager ID 登录；停用账户被拒绝；管理员使用独立入口。 | core/views.py；认证和浏览器测试 |
| FR-AUTH-03 | 服务端限制角色：Supporter 修改自身资料及收藏，经理管理已任命的 ACTIVE 球队，自建控制台不管理 ADMIN 账户。 | core/permissions.py、views.py；admin/views.py；权限测试 |
| FR-AUTH-04 | 登出立即撤销本次登录的 access/refresh，包括轮换后的 refresh；其他独立登录保持有效。 | core/auth_utils.py、authentication.py；认证及真实并发测试 |
| FR-SUP-01 | 个人资料取当前登录用户，不能由请求选择其他用户。 | core/views.py；后端验收测试 |
| FR-SUP-02 | 保存前检查唯一性、邮箱、长度和六位十六进制颜色；非法请求不保存。 | core/serializers.py；后端和浏览器测试 |
| FR-SUP-03 | POST 明确添加 ACTIVE 球队收藏；重复添加保持同一关系。 | core/views.py；收藏验收测试 |
| FR-SUP-04 | DELETE 移除自身收藏；INACTIVE/ARCHIVED 后仍可移除，保留用户和球队。 | core/views.py；收藏验收测试 |
| FR-SUP-05 | 显示所有状态的已收藏球队，状态真实；非 ACTIVE 保留移除按钮，不提供公开详情链接。 | TeamCard.jsx；frontend/e2e/srs.spec.js |
| FR-MGR-01 | 仅未任命经理可认领未占用的 ACTIVE 球队；已有任命时拒绝直接换队。 | core/services.py；TeamAssignment.jsx；验收及并发测试 |
| FR-MGR-02 | 球队变为非 ACTIVE 时，在同一事务清空经理 team/appointed_at，撤销管理资格。 | core/models.py；后端和浏览器测试 |
| FR-MGR-03 | 完整名单包含仍引用本队的全部球员，包括 RELEASED，显示真实状态；无 ACTIVE 任命拒绝管理。 | core/views.py；RosterManagement.jsx；验收测试 |
| FR-MGR-04 | 签约校验姓名、五种位置及可选球衣号 1–99；新球员在服务端固定 ACTIVE。 | core/serializers.py、views.py；边界验收测试 |
| FR-MGR-05 | 仅本队 ACTIVE、未分配球员可进入 1–5 空 slot；已占位或目标已占用则拒绝，原阵容不变；页面仅列空位。 | core/services.py；后端、并发和浏览器测试 |
| FR-MGR-06 | 移除 slot 保留球员和球队关系；全部无 slot 的本队球员为候补，仅 ACTIVE 可分配。 | core/services.py、views.py；经理验收测试 |
| FR-ADM-01 | 独立 /control/login 与自建控制台，接口检查 active ADMIN/staff，普通用户/经理被拒绝。 | admin/views.py；权限和浏览器测试 |
| FR-ADM-02 | Supporter/Manager 账户可查看详情，包含规定身份、联系、状态及颜色资料。 | admin/views.py；AdminUsers.jsx；浏览器测试 |
| FR-ADM-03 | 账户 Edit/Save/Cancel 完整，允许规定姓名/电话/颜色字段，服务端验证长度和格式。 | 账户序列化器；AdminUsers.jsx；验收测试 |
| FR-ADM-04 | 启用/停用保留账户，停用前确认；停用账户不可登录，旧会话撤销。 | 账户模型及认证测试；AdminUsers.jsx；浏览器测试 |
| FR-ADM-05 | 创建支持名称、描述、颜色、状态、年份及可选 slug；检查必填、唯一性、长度、年份 1800–2100；自动 slug 处理碰撞。 | core/serializers.py；AdminTeams.jsx；边界和浏览器测试 |
| FR-ADM-06 | 完整球队编辑支持三种状态及规定字段；无效请求保持原记录，Save/Cancel 完整。 | 球队序列化器；AdminTeams.jsx；验收测试 |
| FR-ADM-07 | 球队改为非 ACTIVE 自动清空任命及时间，保留球队、经理和球员。 | core/models.py；后端验收测试 |
| FR-ADM-08 | 任命检查 active MANAGER、未任命，以及目标 ACTIVE、未占用；页面仅列合格经理。 | core/services.py；AdminTeams.jsx；验收及并发测试 |
| FR-ADM-09 | 单个 replace 请求、单一事务完成替换；新任命失败则旧任命及时间保留。 | core/services.py；失败注入测试；浏览器验证单次请求 |
| FR-ADM-10 | 撤销先确认，再同时清空 team/appointed_at；保留账户、球队和球员。 | core/services.py；AdminTeams.jsx；验收测试 |

主要新增后端验收文件：[test_srs_requirements.py](../backend/backend/core/test/test_srs_requirements.py)、[test_srs_concurrency.py](../backend/backend/core/test/test_srs_concurrency.py)、[test_srs_migrations.py](../backend/backend/core/test/test_srs_migrations.py)。浏览器验收文件：[srs.spec.js](../frontend/e2e/srs.spec.js)。

## 数据设计与完整性

[0003_srs_reference_schema.py](../backend/backend/core/migrations/0003_srs_reference_schema.py) 实际改变存储结构并映射原数据：

- User.role 和 Team.status 使用 1–3 的 SmallIntegerField，并有 SQL CHECK。
- 新增 PositionType（固定 5 行）和 PlayerStatus（固定 4 行）。Player.position/status 是实际 PROTECT 外键；固定 ID/标签配对有 SQL CHECK，固定行在 ORM 删除路径受保护。
- Player 的 joined_at 数据库列改为 created_at，原时间保留；旧 API joined_at 兼容保留。
- ManagerProfile.team/appointed_at 同时空或同时非空，有 SQL CHECK；任命、替换、撤销、球队失效和删除均维护该规则。
- 年份 NULL 或 1800–2100、球衣号 NULL 或 1–99、slot 1–5 同时具有 API 验证和 SQL CHECK。
- 每用户至多一个经理档案、每球队至多一个经理、每球员至多一个 slot、同队 slot 唯一、用户/球队收藏对唯一。
- 球员变更球队或状态，与清除不兼容 slot 同一事务完成，覆盖 model.save 和 QuerySet.update 的应用路径；清理失败整体回滚。
- 球队删除将球员 team 置空、清理 slots、清空经理任命；用户删除级联档案和收藏；球员删除级联 slot。
- 跨表角色、球队资格和 slot 相容性由受控服务与事务维护，不冒充单表 SQL CHECK。注册只创建 Supporter；管理端创建 Manager 时在同一事务创建档案。原始 SQL 等绕过应用的写入不属于受控入口。

JSON 继续使用 USER/MANAGER/ADMIN、ACTIVE/INACTIVE/ARCHIVED 和位置标签，前端不依赖数据库整数编码。公告、审计、天气及 XML/SOAP 扩展保留，但不能替代核心 FR。

## 验收与迁移

当前验收命令和结果见 [TESTING.md](TESTING.md)。核心测试按要求位于 `backend/backend/core/test/`，完整测试还包含管理员测试。

最终结果：后端 110/110 通过；应用代码行与分支综合覆盖率 95%；已安装的 Google Chrome（154.0.8037.98）8/8、Chromium 8/8、Firefox 8/8 通过且没有重试；前端 lint/build、Django check、迁移一致性检查与显式生产配置下的 check --deploy 全部通过。这些结果是已执行场景的证据，不等同于对所有输入的形式化证明。Google Chrome 使用单独的 channel 配置，符合 Assignment 2 第 6 页指定的主要评估浏览器，报告与 Chromium/Firefox 结果分开保留。

迁移先在现有库独立副本上完成升级、回退、再次升级，核对账户、球队、球员、档案、收藏和 slot 的记录及 ID。另有测试验证非法旧值会导致迁移原子失败，仅不合法派生关系会清理，以及 flush 后参考行重建。

随后实际应用数据库已成功升级至 0003：8 个账户、7 支球队、54 名球员、5 个经理档案、2 条收藏和 35 个 slot 均保留；按预期编码和时间字段映射核对全部原字段及 ID，SQLite integrity_check 正常且无外键违规。迁移前备份位置及 SHA-256 见 [SRS_VERIFICATION.json](SRS_VERIFICATION.json)。未用 demo 初始化覆盖该数据库。

回退旧结构的限制：原先未任命经理的伪任命时间在升级时正确清为 NULL，回退无法恢复被丢弃的旧时间，只能满足旧非空结构而补当前时间。需要完整恢复原状态时使用迁移前备份。

[SRS_COMPLIANCE_AUDIT.md](SRS_COMPLIANCE_AUDIT.md) 和 SRS_AUDIT_EVIDENCE.json 是修复前的历史快照，不能当作当前状态；以本记录、TESTING.md 和重新执行的结果共同核对。
