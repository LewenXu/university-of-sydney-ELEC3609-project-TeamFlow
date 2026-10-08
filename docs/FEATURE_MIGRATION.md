# TeamFlow 功能迁移与 SRS 规则

当前版本以小组提交的 Assignment 1 SRS 为业务规则来源。原 Java 系统的种子球队、经理 ID 和球员数据得到保留；存在规则冲突时，采用 SRS 中明确规定的行为。

| 原能力 / SRS 工作流 | 当前 Django/React 实现 | 验收规则 |
| --- | --- | --- |
| 经理 ID 登录 | `resolve_login_user` + `ManagerProfile.legacy_manager_id` | ID 只是登录标识，必须同时提供密码；停用账户不可登录 |
| 自助认领球队 | `LeagueService.assign_manager_to_team` | 经理无当前任命，目标 ACTIVE 且无经理；已有任命必须拒绝 |
| 退出球队 | `LeagueService.withdraw_manager` | 清空 team 与 appointed_at，保留账户、球队和球员 |
| 管理员替换经理 | `LeagueService.replace_team_manager` | 在一个事务内解除旧任命并建立新任命；失败保留原任命 |
| 球队停用/归档 | `Team.save` / 状态更新服务 | 同一事务清空经理任命及时间 |
| 签约球员 | `LeagueService.sign_player` | 当前 ACTIVE 球队，姓名/位置/球衣有效，创建状态必须 ACTIVE |
| 完整名册 | `/api/manager/roster/` + `RosterManagement` | 包括仍引用该球队的 Released 球员；无 slot 的全部进入派生候补 |
| 五个首发位置 | `ActiveSlot` + SQL 范围/唯一性约束 | 仅 ACTIVE 本队球员进入空位；占位或已分配球员的请求拒绝且不改变阵容 |
| 回到候补 | `LeagueService.return_to_waitlist` | 删除 slot，保留 Player 及 team |
| 普通用户收藏 | 显式 POST / DELETE favourite | 添加幂等且仅 ACTIVE；所有状态已有收藏显示且可移除 |
| 数据持久化 | Django ORM 与版本化迁移 | 八张 SRS 业务表、真实参考 FK、整数编码、CHECK 和原子生命周期 |
| XML / SOAP | `/services/league.xml`、`/services/league.soap` | 与 JSON 读取相同 ORM 数据，包含五个位置及派生候补 |
| 原种子数据 | `python manage.py seed_demo` | 7 队、5 名经理、52 球员及 35 个首发关系；重跑不重复创建 |

原 Java 代码中的“直接换队”和“覆盖目标首发位置”不再作为迁移目标：Assignment 1 分别要求拒绝已有任命和首发冲突。对应测试已改为断言拒绝后数据不变。

普通注册、个人资料、管理员账户/球队详情与编辑均按 SRS 实现。公告、审计、管理员球员管理、天气、XML/SOAP、CSV、Docker 和 CI 是扩展；它们不替代任何 SRS 核心需求。

参见 [28 项 SRS 实现与验收映射](SRS_IMPLEMENTATION.md)、[架构](ARCHITECTURE.md)、[API](API.md) 与 [测试说明](TESTING.md)。
