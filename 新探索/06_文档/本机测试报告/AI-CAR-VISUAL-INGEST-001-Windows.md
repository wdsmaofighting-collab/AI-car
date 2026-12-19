# AI-CAR-VISUAL-INGEST-001 Windows 独立验收报告

## 结论

**通过。**

在最新 HEAD `5a26fb0f1bc8717a874e8bf2d1e8c1a6a45abc86` 上完成 Windows 独立验收：

- 新增素材接入定向测试 8 项全部通过。
- 既有素材/视觉回归 6 组共 75 项全部通过。
- 合计 83 项，无失败、无错误。
- `compileall` 通过。
- 合法合成图片技术预检通过，且仍强制 `human_rights_review_required=true`。
- 缺失 SHA、视频素材、超像素图片均 fail closed，CLI 退出码符合约定。
- 预检报告不含临时素材根目录绝对路径。
- 预检前后 manifest 与素材 SHA 不变，未生成预览图、视频或其他媒体文件。
- EXIF Orientation 方向归一独立验证通过。
- 测试前后 worktree 均 clean。

本轮未使用真实车型素材，未运行渲染、FFmpeg、editorial_lab、数据刷新或发布。

## 执行基线

| 项目 | 值 |
| --- | --- |
| 仓库 | `wdsmaofighting-collab/AI-car` |
| 分支 | `feat/ai-car-visual-copy-upgrade` |
| HEAD | `5a26fb0f1bc8717a874e8bf2d1e8c1a6a45abc86` |
| HEAD 说明 | `test(visual): cover corrupt image and read-only intake` |
| 执行方式 | 仓库外 detached worktree |
| 操作系统 | Windows 10.0.19045 |
| PowerShell | 7.6.4 |
| Python | 3.13.18 |
| Pillow | 13.0.0 |
| 测试前 worktree | clean（0 行） |
| 测试后 worktree | clean（0 行） |

主工作区存在 7 项未提交修改，按要求未 stash/reset/clean，未切换主工作区分支，全部验证在仓库外 detached worktree 完成。

日志保留位置：`%TEMP%\AI-CAR-VISUAL-INGEST-001-20261219-131241`

## 逐项命令与结果

所有命令均在 `新探索/05_脚本` 目录运行。

| 命令 | 退出码 | 测试数 | 结果 |
| --- | --- | --- | --- |
| `python -m unittest discover -s tests -p "test_editorial_visual_intake.py" -v` | 0 | 8 | OK |
| `python -m unittest discover -s tests -p "test_editorial_visual_assets.py" -v` | 0 | 10 | OK |
| `python -m unittest discover -s tests -p "test_editorial_visual_plan.py" -v` | 0 | 10 | OK |
| `python -m unittest discover -s tests -p "test_editorial_visual_media.py" -v` | 0 | 17 | OK |
| `python -m unittest discover -s tests -p "test_editorial_visual_storyboard.py" -v` | 0 | 10 | OK |
| `python -m unittest discover -s tests -p "test_editorial_visual_workflow.py" -v` | 0 | 19 | OK |
| `python -m unittest discover -s tests -p "test_editorial_shot_templates.py" -v` | 0 | 9 | OK |
| `python -m compileall -q core tests tools` | 0 | — | PASS |

无失败 traceback。

## 新增素材接入测试

`test_editorial_visual_intake.py` 共 8 项，全部通过：

1. 合法图片技术预检通过，但仍要求人工权利审核。
2. 缺失 manifest SHA 时 fail closed，并返回计算出的 SHA。
3. manifest SHA 匹配但图片损坏时 fail closed。
4. 视频素材明确不支持。
5. 报告不暴露绝对素材根目录。
6. 像素上限失败时只报告失败，不进入渲染。
7. CLI 技术预检通过返回 0，不完整清单返回 3。
8. 非法像素上限被拒绝。

## CLI 行为独立探针

使用临时目录内的合成图片和假视频字节独立调用 CLI，未使用真实车型素材。

| 场景 | 退出码 | 关键结果 |
| --- | --- | --- |
| 合法合成图片 | 0 | `technical_ready=true` |
| 缺失 SHA | 3 | `sha256_missing` |
| 视频素材 | 3 | `unsupported_media_type` |
| 超过像素上限 | 3 | `image_decode_failed` |
| manifest 不存在 | 2 | 参数/IO 错误路径 |

合法图片报告同时满足：

```text
human_rights_review_required=true
rendered=false
files_modified=false
assets[0].path=front.png
report_contains_temp_absolute_path=false
computed_sha256_matches_actual=true
```

`human_rights_review_required=true` 仅表示仍需人工审核来源与许可，不代表法律授权已经取得或已被证明。

## EXIF 方向归一

独立构造 40×20、Orientation=6 的合成 JPEG：

```text
CLI exit=0
reported dimensions={"width": 20, "height": 40}
orientation_applied=true
```

说明实际解码后按 EXIF 方向归一，再输出尺寸。

## 只读性证据

对合法 PNG 与假视频夹具建立基线文件快照，记录每个文件的相对路径和 SHA-256，然后执行预检：

```text
manifest_sha_unchanged=true
asset_tree_unchanged=true
asset_file_count_before=2
asset_file_count_after=2
generated_media=[]
image_sha_unchanged=true
asset_tree_after_failure_cases=true
```

预检前后素材树完全一致；缺失 SHA、视频、超像素三类失败场景执行后，素材树仍与基线一致。未生成静态预览、contact sheet、视频或其他媒体文件。

## 边界与合规

- 未接入或下载任何真实车型素材，只使用程序生成的合成图片与假视频字节。
- 未修改、复制、移动、删除用户素材或 manifest。
- 未生成静态预览图或 contact sheet。
- 未运行 `render_video`，未启动 FFmpeg。
- 未执行 `editorial_lab`、`samples`、`--run`、数据刷新或发布。
- 未修改源代码、测试代码或任务文件。
- 未触碰 main、009-R2，未启动 010。
- 未 stash、reset、clean、force push；未创建或合并 PR。
- 只新增本报告，worktree 保持 clean。

## 验收判定

AI-CAR-VISUAL-INGEST-001 的全部 Windows 验收条件满足：

- 新增定向测试 8/8；
- 既有视觉回归 75/75；
- compileall 通过；
- 技术预检、人工权利标记、fail closed 和退出码符合约定；
- 报告无本机绝对路径；
- manifest 与素材只读性得到验证；
- 未生成媒体、未渲染、未发布。

**最终判定：通过。真实静态预览、视频渲染、音频合成和生产写入仍需后续独立任务授权。**
