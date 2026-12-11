# -*- coding: utf-8 -*-
"""形态插件接口契约（铁律 68）。

每类形态一个子包，实现本接口；注册表按 `form_id` 登记。
新增形态 = 新建子包实现接口 + 注册表加一行 + 轮转表加槽位，core 与既有插件零改动。
"""


class FormPlugin:
    """形态插件基类。子类覆盖需要的方法；未覆盖的给默认兜底。"""

    #: 形态标识，如 "compare" / "single" / "rank"
    form_id = ""
    #: 中文名，供台账与清单展示
    label = ""
    #: 形态参数：时长 / 行数 / 动效 / 封面帧等
    default_spec: dict = {}

    def pick_week(self, ctx, used):
        """选题：返回本周该形态的台账行骨架列表（日期/时点/车型/主题）。

        ctx 含周日期、价位段、已用车系/品牌；used 用于周内去重。
        """
        raise NotImplementedError

    def compose_copy(self, rec, idx):
        """文案：返回 标题 / 短标题 / 配音 / 描述（含 2~3 精准话题）。"""
        raise NotImplementedError

    def render(self, rec, idx):
        """出图：返回成图绝对路径。"""
        raise NotImplementedError

    def compose_video(self, rec, idx, force=False):
        """成片：配音 → 合成 → 封面，返回 {ok, mp4, cover, ...}。

        默认走 `_kit/video_kit`（short-video-kit 的 svk 管线）。
        形态要换动效/音色/时长时覆盖本方法即可，不影响其它形态。
        """
        from ._kit import recipes
        return recipes.video(self.form_id, rec, idx, force=force)

    def check(self, rec, prof):
        """形态专属自检，返回问题列表；通用项由 core.gate 统一跑。"""
        return []

    # ---- 编排钩子（可选覆盖）----
    def fill_rows(self, rows, slots, ctx, used):
        """排期编排：把本形态的槽位填成台账行并追加进 `rows`。

        ctx 携带 month / compare_pool / week_idx / mode 等编排上下文；
        used 为跨形态避让车系集合（可写回）。默认空实现，插件按需覆盖。
        """
        return []
