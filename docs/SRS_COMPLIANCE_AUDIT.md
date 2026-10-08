# TeamFlow 与 Assignment 1 的一致性审查

> 本文及 `SRS_AUDIT_EVIDENCE.json` 是修复前的历史快照。后续修复、当前对应关系和验收结果见 [SRS_IMPLEMENTATION.md](SRS_IMPLEMENTATION.md)。请勿将本文的旧缺陷状态当成当前版本结论。

审查日期：2026-10-08。对象：当前本地 Django/React 工程。依据：`ELEC3609 Assignment 1 (2).pdf`（39 页，System & Database Design Report）中的 28 项 FR、ERD、完整性约束和线框交互；另参考 `asm2.pdf` 的 Assignment 2 评分标准。

**结论：当前程序不能认定为严格满足全部 SRS，也不能认定为书面 rubric 满分。** 已存在可复现的业务规则冲突、数据库设计偏差和管理端操作缺失。本文是审查快照，本轮没有修改业务代码、迁移文件或既有测试断言，没有提交或 push。

这份 Assignment 1 PDF 是小组设计报告，并不是教师发布的 Assignment 1 评分细则。因此可以核验“实现是否符合这份设计”，但不能据此证明 Assignment 1 报告本身获满分。Assignment 2 的功能评分又依赖演示视频，项目管理依赖真实协作历史；这些也不能由本地代码单独保证。

## 1. 核验范围与证据

- 阅读 PDF 的功能需求、数据模型、完整性规则、线框交互与追踪矩阵；查看 ERD 和关键线框的渲染图。
- 对照模型、迁移、序列化器、权限、服务、API、React 页面及既有测试。
- 在 Django 临时测试数据库运行 30 个定向探针，数据最后回滚并销毁测试数据库，未修改应用数据库。
- 定向探针刻意围绕疑似缺陷选取，27 个观察点与严格 SRS 预期不符，另 3 个对照观察点符合。**这不是 30 项独立 FR，也不是成绩或系统通过率。** 同一缺陷可能影响多个条款，同一条款也可能有多个观察点。
- 重新运行现有完整后端测试：62/62 通过，Django system check 无问题。既有测试没有全部按本 PDF 的验收条件编写，其中部分断言与本 PDF 相反。
- 本轮未重新执行 Chrome/Firefox 交互、前端 lint/build 或覆盖率计算；前端缺口来自组件源码和设计稿对照。此前文档中的 97% 覆盖率不能当成本次 SRS 合规率。

机器可读观察记录见 [SRS_AUDIT_EVIDENCE.json](SRS_AUDIT_EVIDENCE.json)。临时复现脚本保存在 `C:/Users/13267/AppData/Local/Temp/teamflow-srs-review-20261008/probe.py`，不会被 Django 的正式测试发现机制加载。

## 2. 28 项功能需求逐项对应

“对应”表示本次检查的功能路径与 FR 相符，不是对所有输入、所有并发情况或最终得分的保证；“部分”表示主路径存在但有明确缺口；“冲突”表示已有实现采取了相反规则；“缺失”表示关键行为未实现。线框细节另见第 4 节。

| FR | PDF 页 | 需求与当前实现 | 结论 |
| --- | --- | --- | --- |
| FR-PUB-01 | 6、17、21 | 首页须显示全部 ACTIVE 球队；`HomeSummaryView` 截断为前 4 队，7 队探针只返回 4 队。Explore 页能显示全部不能代替首页要求。 | 部分 |
| FR-PUB-02 | 6、22 | `TeamListView` 去除首尾空格，对 local_name/team_name/description 做 icontains；空串返回全部 ACTIVE。定向大小写/空格检索符合。 | 对应 |
| FR-PUB-03 | 6、23 | ACTIVE 详情提供球队、经理、完整 players 和已占用 slots；前端补齐五个位置，并从无 slot 球员派生候补标记/数量。非 ACTIVE 详情 404，归档探针符合。 | 对应 |
| FR-AUTH-01 | 6、24 | 用户名/邮箱唯一、确认密码等存在；后端不强制 first_name/last_name，密码相似性验证未传入待注册用户。最短密码配置及 HTML 为 10，文档为 8。缺姓名及密码等于用户名均能注册。 | 部分 |
| FR-AUTH-02 | 7、25 | 普通登录支持 username/email 和 manager ID；停用账户被拒绝，管理员走独立入口。 | 对应 |
| FR-AUTH-03 | 7 | Manager/Admin 专属接口有角色校验，自己资料从 request.user 获取；收藏接口只有 IsAuthenticated，经理也能写收藏，违反第 18 页限定的 Supporter 写权限。 | 部分 |
| FR-AUTH-04 | 7、27 | 浏览器 cookie 被清除且 refresh 被拉黑；旧 access JWT 登出后仍可访问受保护 API，重放探针返回 200，缺后端即时会话失效。 | 部分 |
| FR-SUP-01 | 7、27 | `/auth/me/` 读取当前用户，Profile 展示规定资料，不能通过该接口选择其他用户。 | 对应 |
| FR-SUP-02 | 7–8、27 | 自己资料编辑具备唯一性、长度、邮箱和色值验证，验证在保存前执行；非法色值探针返回 400。 | 对应 |
| FR-SUP-03 | 8、23 | 现有 toggle 每次反转关系；连续两次相同添加请求会删除已有收藏，缺明确且幂等的添加行为。 | 部分 |
| FR-SUP-04 | 8、26 | ACTIVE 收藏可移除且保留用户/球队；非 ACTIVE 球队查询失败，归档收藏移除返回 404，关系保留。 | 部分 |
| FR-SUP-05 | 8、26 | dashboard API 只返回 ACTIVE 收藏，INACTIVE/ARCHIVED 收藏被隐藏；TeamCard 固定 Active 标签和详情链接，不能直接满足非 ACTIVE 卡片规则。 | 部分 |
| FR-MGR-01 | 8、29 | 校验目标 ACTIVE/无其他经理，但没有拒绝“经理已有任命”；API 返回 200 并直接换队，页面提供 Switch。 | 冲突 |
| FR-MGR-02 | 9、28 | 球队从 ACTIVE 改为 INACTIVE/ARCHIVED 未自动清除经理任命；停用后的 team_id 仍保留。 | 缺失 |
| FR-MGR-03 | 9、30 | roster API 排除 RELEASED，违反“所有仍引用该球队的球员”；仅校验 team 非空，非 ACTIVE 球队仍能返回 roster；页面也没有渲染 all_players 完整名册表。 | 部分 |
| FR-MGR-04 | 9、30–31 | 姓名、位置、球衣验证及球队资格校验存在；PlayerSerializer 允许 status 写入，经理可创建 INJURED 球员而非必须 ACTIVE。 | 部分 |
| FR-MGR-05 | 9、30–31 | 校验状态、归属和 1–5；但先删除球员原 slot 和目标 slot，再创建，冲突时静默移动/替换，而 SRS 要求拒绝且原数据不变。 | 冲突 |
| FR-MGR-06 | 9、30–31 | 移除 slot 保留 player/team；但候补排除仍归属球队的 RELEASED 球员，且移除服务缺 ACTIVE 球队检查。 | 部分 |
| FR-ADM-01 | 10、32–33 | 自建管理页和独立登录，后端要求 active、ADMIN 和 is_staff，普通用户/经理被拒绝。 | 对应 |
| FR-ADM-02 | 10、34 | 用户列表 API 含资料字段，但没有选中账户的详情功能：detail GET 为 405，页面没有 View，也未显示全部规定资料。GET 本身不是 SRS 指定的协议，真正缺口是没有可用的详情界面。 | 部分 |
| FR-ADM-03 | 10、34–35 | PATCH 序列化器支持姓名/电话/色值及校验；页面只有创建、启停，缺选中账户的 Edit/Save/Cancel 流程。 | 部分 |
| FR-ADM-04 | 10、34–35 | 启用/停用 API 和按钮存在，账户记录保留，登录检查 active；线框中的停用确认步骤仍缺失。 | 对应（FR）；线框不完整 |
| FR-ADM-05 | 11、36–37 | 创建和唯一 slug/名字/色值等存在；后端接受 founded_year=1799、2101，status/accent_color 可省略；创建表单无法选择 status 或自定义可选 slug。 | 部分 |
| FR-ADM-06 | 11、36–37 | PATCH 支持相关字段但缺年份范围；页面没有完整 Edit 表单，只能 ACTIVE/INACTIVE 切换，不能按设计编辑资料/设为 ARCHIVED。 | 部分 |
| FR-ADM-07 | 11、36–37 | 与 MGR-02 同一缺陷：修改状态未在同一事务清除任命。 | 缺失 |
| FR-ADM-08 | 11、36–37 | 有分配入口且校验目标；缺经理账户 active、role、无当前任命的服务端资格检查，停用经理分配探针返回 200。 | 部分 |
| FR-ADM-09 | 11–12、36–37 | 没有原子替换操作或页面入口；replace 返回 Unsupported action，assign 到已占球队被拒绝。先 withdraw 再 assign 是两次请求，不能满足失败时保留原任命。 | 缺失 |
| FR-ADM-10 | 12、36–37 | withdraw API 保留账户/球队，但管理页没有 Remove Assignment 确认流程；撤销后 appointed_at 未清空，违反数据库规则。 | 部分 |

不把状态数量换算为评分：rubric 不是每个 FR 等权计分，以上条款也有共享缺陷。

## 3. 数据模型与数据库约束

### 3.1 八张规定业务表

| PDF 规定表 | 当前模型 | 结论 |
| --- | --- | --- |
| CUSTOM_USER | CustomUser | 存在；role 为字符串而非 SMALLINT {1,2,3} |
| MANAGER_PROFILE | ManagerProfile | 存在；appointed_at、生命周期和资格规则不符合 |
| TEAM | Team | 存在；status 为字符串，年份范围约束缺失 |
| PLAYER | Player | 存在；position/status 为字符串，缺规定 FK；joined_at 与 ERD 的 created_at 名称不同 |
| ACTIVE_SLOT | ActiveSlot | 存在；唯一性存在，SQL 1–5 CHECK 缺失，冲突语义相反 |
| FAVOURITE | Favourite + 显式 M2M through | 存在；复合唯一约束存在，写权限及列表/移除语义不符合 |
| POSITION_TYPE | 无 | 缺失；没有固定 1–5 参考数据、标签唯一性和 PROTECT FK |
| PLAYER_STATUS | 无 | 缺失；没有固定 1–4 参考数据、标签唯一性和 PROTECT FK |

Announcement、AuditLog、ExternalApiSnapshot 是扩展，不能代替 SRS 指定的两张参考表。字符串 choices 本身不必然是错误数据库设计，也不能仅据此断言不满足 3NF；这里的问题是它明确不同于已提交设计中的结构和引用完整性约束。

### 3.2 严格完整性差异

1. **经理任命时间。** 第 17 页要求 team_id/appointed_at 同时 NULL 或同时非 NULL，存在数据库 CHECK。当前 appointed_at=auto_now_add，即“档案创建时间”，未任命也有值，任命不重设，撤销/失效/球队删除不清空，也没有 CHECK。
2. **参考表与整数域。** 第 12、17–19 页要求 User.role/Team.status 整数编码与受限取值，以及 Player 的两个参考 FK。需新增参考模型、固定数据迁移、PROTECT 与代码范围约束；既有字符串需安全映射，不能靠增加两个未使用的空表满足。
3. **球队年份。** 第 17 页要求 NULL 或 1800–2100 的数据库约束。当前连 serializer 也不拒绝范围外正整数；1799/2101 均创建成功。
4. **球衣和 slot 的数据库 CHECK。** validators 不能代替 SQL CHECK。临时库通过 QuerySet.update 成功写入 jersey_number=100 和 slot_number=6。需保留 API 验证，同时新增数据库范围约束。
5. **球员改变状态/球队时的原子清理。** 第 18 页要求球员变更与删除不兼容 slot 在同一事务。当前 AdminPlayerWriteSerializer 先保存后删除，未包裹 atomic；模拟清理抛出异常后，球员变成 INJURED 而 slot 仍存在。
6. **经理档案与角色的一致性。** 当前 OneToOne 只能保证最多一个档案，不单独保证“MANAGER 恰好一个、其他角色零个”；管理员创建 MANAGER 的现有路径已采用 atomic，但模型/分配服务仍不验证所引用用户的 MANAGER 资格。应统一创建/角色变更路径并验证存量数据，不能把跨表条件假装成普通字段检查。
7. **已有正确删除关系。** Team→Player 为 SET_NULL，Team→ActiveSlot 为 CASCADE；User→ManagerProfile/Favourite 为 CASCADE；Player→ActiveSlot 为 CASCADE，与相应设计方向一致。Team 删除后经理 team 为空但 appointed_at 仍保留的问题需另行修复。
8. **派生数据。** 大部分 count 从 ORM 派生，没有额外维护总数，是正确方向；但经理 roster/waitlist 和收藏过滤条件偏离 SRS，派生算法本身仍需改。

核心证据文件：

- [models.py](../backend/backend/core/models.py)：字段、关系与约束。
- [0001_initial.py](../backend/backend/core/migrations/0001_initial.py)：最初迁移设计。
- [serializers.py](../backend/backend/core/serializers.py)：注册、球队、球员、账户校验与更新。
- [services.py](../backend/backend/core/services.py)：任命和首发事务行为。
- [views.py](../backend/backend/core/views.py)：首页、收藏、经理完整名册与权限。
- [admin views.py](../backend/backend/administration_panel/views.py)：管理端资源操作。

## 4. 线框与页面对应

SRS 线框是低保真设计，不要求照搬颜色、装饰、像素位置。需要对应的是页面信息、可用操作和验证/确认流程。

| 设计页面 | 当前差异 | 必需修正 |
| --- | --- | --- |
| 首页（21） | 只渲染 featured_teams 前 4 队 | 返回并展示全部 ACTIVE |
| 收藏 dashboard（26） | 隐藏非 ACTIVE；卡片固定 Active 标签/详情链接 | 返回全部收藏，按真实状态展示，仅 ACTIVE 可进入详情；所有状态可移除 |
| 经理任命（28–29） | 已任命时仍展示 Switch | 无任命才能自助认领；与撤销操作区分，服务端也拒绝已有任命请求 |
| 经理完整名册（30–31） | 仅首发卡片和候补表，未使用 all_players 渲染完整 roster | 增加完整 roster 表及真实状态；全部无 slot 球员进入候补；仅 ACTIVE 球员可分配 |
| 经理 slot 选择（30–31） | 下拉框列出所有位置，包括已占用 | 只允许选空位；后端再次验证；冲突返回错误且保持原阵容 |
| 管理员账户（34–35） | 缺 View/Edit，启停直接请求 | 增加详情、允许字段的编辑/取消/错误提示、停用确认 |
| 管理员球队（36–37） | 创建表单缺 status/可选 slug；没有完整编辑、Replace、Remove Assignment | 增加创建/编辑字段及三种状态，经理分配/原子替换/撤销确认；候选经理按 active+role+unassigned 筛选 |

相关页面：`frontend/src/pages/admin/AdminUsers.jsx`、`AdminTeams.jsx`；`frontend/src/pages/manager/RosterManagement.jsx`、`TeamAssignment.jsx`；`frontend/src/components/TeamCard.jsx`。

## 5. 对 Assignment 2 rubric 的影响

| rubric 项 | 当前能支持的证据 | 满分判定缺口 |
| --- | --- | --- |
| Database (4%) | 有 ORM、真实模型、O2O/O2M/M2M 和外部缓存 | 与已提交 ERD 的参考表、字段类型、CHECK 和事务规则不一致；不能据表数够用就认定满分 |
| User Authentication (4%) | 登录、注册、JWT、锁定/限流、refresh 旋转存在 | 注册相似性/必填项及旧 access token 登出后可重放；rubric 第 4 页明确要求 logout 使 session 失效 |
| Admin Panel (2%) | 自建且受权限保护的管理页面存在 | 设计中的详情、编辑、替换、撤销流程缺失；候选经理资格未完全由后端执行 |
| AJAX / CSS and JavaScript (各 3%) | 模块化 React、Axios、反馈组件存在 | 页面功能缺失不能靠样式抵消；修复后仍需在 Chrome/Firefox 逐条验收，单看源码不能给满分 |
| Working Functionalities (5%) | 多项真实且受认证保护的业务功能存在 | 第 7 页要求 SRS 核心功能完整，第 9 页要求完整、可靠、连贯；上述核心规则冲突未消除，且此项从演示视频评分 |
| Backend Testing (3%) | 本轮完整 62 测试通过 | 部分测试验证了与 SRS 相反的行为；rubric 第 10–11 页强调有意义的真实正常/失败场景及持续开发测试，覆盖率数字不能代替正确断言 |
| Project Management (2%) | 本地工程有组织结构和相关文档 | 需课程仓库中真实成员贡献、分支、PR 和 review 历史。本轮未重新检查远程仓库，不能据旧快照断言当前状态 |
| 其他架构/API/Modern Web 项 | 已有结构与扩展可提供相关证据 | 本轮重点是 SRS 对应，不把此前检查当作本轮重新验证，也不据此给出这些项的满分保证 |

PDF 第 4 页将公告、审计、管理员球员管理、天气、XML/SOAP、CSV、分析、部署与 CI/CD 列为扩展。这些可支持 Assignment 2 某些技术评分项，但不替代缺失的 SRS 核心行为。

## 6. 修正顺序与验收标准

### 第一批：数据库和核心业务规则

1. 将参考表、整数编码和必要 CHECK 通过新迁移落实，保留存量数据并映射旧字段；统一 API 和前端对标签/编码的约定。
2. 集中处理经理任命：自助认领拒绝已有任命；管理员分配验证全部资格；新增原子替换；撤销/状态失效/删除同步维护 team_id 与 appointed_at。
3. 首发分配遇到占用/已有 slot 即拒绝，不先删除任何原关系；球员跨队/非 ACTIVE 状态更新和 slot 清理必须原子化。
4. 除无 ACTIVE 任命外拒绝全部经理 roster/变更操作；完整名册与候补根据 team FK 和 slot 有无派生，不能擅自排除 RELEASED。

### 第二批：收藏、注册、会话与管理页面

5. 明确收藏 add/remove API：add 幂等且只允许 ACTIVE；remove 允许所有状态；二者限定 active Supporter；列表返回全部既有关系。
6. 后端要求注册姓名；使用包含提交 username/first_name/last_name/email 的候选用户执行密码相似性检查；将 8/10 的政策与最终认可 SRS 统一。
7. 提供可在后端撤销当前 JWT 会话的方案，如 sid 会话记录/撤销状态，并让该会话的 access 和 refresh 都立即失效；不能仅靠删除浏览器 cookie。
8. 补齐账户详情/编辑、球队完整编辑、创建状态、归档操作、经理替换/撤销确认；修正收藏卡片和经理完整名册。
9. 首页取消固定 4 队限制。

### 第三批：测试和提交证据

10. 按 FR 编写测试，先纠正“允许直接换队、覆盖占位、隐藏仍签约 RELEASED”的现有断言。测试与业务实现同时改变，不能只把失败断言改成通过。
11. 增加失败不改数据、原子替换回滚、停用解绑、归档收藏、注册相似性、登出旧 token 重放、CHECK 绕过 serializer 等场景；对 SQLite 下并发写入另做实际验证，不把 select_for_update 的出现当作并发正确证明。
12. 从空库和现有数据升级各验证一次；运行完整后端测试与覆盖率，再执行 Chrome/Firefox、lint/build。按 28 项 FR 留存可复核证据。
13. 同步 README/API/架构/迁移说明。README 和 FEATURE_MIGRATION 当前描述的 direct switch/自动替换占位与这份 SRS 相反，修复后必须同步更新。
14. 视频按 FR 展示核心正常及关键失败流程；课程仓库保留真实成员协作历史、PR/review；报告描述应与最终实现一致。

**完成标准：每条 FR 有实现入口、后端验收断言和可演示页面；ERD/约束与实际迁移一致；正常与拒绝路径均符合设计。即使达到该标准，也应表述为“已逐项核验符合要求”，最终成绩仍由教师按完整提交材料判定。**
