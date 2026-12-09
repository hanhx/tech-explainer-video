# 本机可选音色

这是配音任务的可选注册层，不是通用 Skill 的内置声音。个人录音、试听和机器路径留在本机；未配置的机器仍可用用户提供的音频或其他后端，不自动下载模型、克隆声音或切换系统音色。

## 选择与沿用

1. 运行 `python3 "$SKILL/scripts/voice_profiles.py" list` 查看本机已注册的名称。
2. 优先采用本轮用户明确指定的声音；其次沿用当前工程的 `voice_profile.id`；新工程才采用本机 `default_profile`。用户说“候选音色”时读取本机 `candidate_profile`；多个候选且无映射时再补问。
3. 使用 `resolve <id>` 验证参考哈希、文字和本地 Base 模型。需要本机运行参数时可加 `--output "$PROJECT/.local/voice-profile.json"`。这个解析文件包含本机路径，不能打进源码包。
4. 在工程中记录 `voice_profile.id`、`reference_sha256`、`profile_fingerprint` 与实际采用的生成/后处理条件。这些记录不能替代音频本身的哈希和听感验收。

已有指定音频时优先复用。使用其他 TTS 后端时，先查现有运行环境和该后端实际支持的声音，凭据从本机环境或已有安全配置读取。

切换名称只改变后续生成条件，不会把已存在的音频变成新音色。保留已认可的录音，在新目录生成所选声音的片段，重测字幕与动画时间；不改写已有锁定哈希以掩盖覆盖。不重复询问已明确的音色选择。

本机常用名称可使用 `my-voice-lively`（个人明快版）和 `ono-anna`（固定参考的候选音色）。它们是否可用、哪个默认，以本机注册文件为准；不要把某个用户的选择变成其他机器的默认。

## 注册文件

默认位置是 `$XDG_CONFIG_HOME/manim-tech-explainer-video/voices.json`；未设置 XDG_CONFIG_HOME 时为 `~/.config/manim-tech-explainer-video/voices.json`。也可用 `MANIM_VOICE_CONFIG` 或命令行 `--config` 指定。注册文件的基本形状：

~~~json
{
  "schema_version": 1,
  "default_profile": "my-voice-lively",
  "candidate_profile": "ono-anna",
  "runtime": {
    "python": "~/.venvs/qwen-tts/bin/python",
    "model_id": "Qwen/Qwen3-TTS-12Hz-1.7B-Base",
    "model_path": "~/.local/share/manim-tech-explainer-video/models/qwen3-tts-base",
    "device": "auto",
    "attn_implementation": "sdpa"
  },
  "profiles": {
    "my-voice-lively": {
      "label": "我的声音 · 明快版",
      "backend": "qwen3-tts-base",
      "reference_audio": "~/.local/share/manim-tech-explainer-video/voices/my-voice/reference.wav",
      "reference_sha256": "sha256-of-the-selected-reference-file",
      "reference_text": "与录音严格对应的文字",
      "generation": {"language": "Chinese", "non_streaming_mode": true, "max_new_tokens": 384},
      "processing": {"tempo": 1.06, "pitch_semitones": 0, "sentence_ending": "exclamation"}
    }
  }
}
~~~

注册文件里的机器路径是本机配置，不能复制进通用模板。个人参考素材可放在 `~/.local/share/manim-tech-explainer-video/voices/` 或用户指定的稳定位置；不要依赖聊天附件临时目录。注册新个人声音时由用户提供参考与对应文字，不自行获取其他人的录音。

## 生成条件

两种已注册声音都可采用 Qwen Base 的固定参考方式：

~~~python
profile = resolved_profile
prompt = model.create_voice_clone_prompt(
    ref_audio=profile["reference_audio"],
    ref_text=profile["reference_text"],
    x_vector_only_mode=False,
)
# 同一轮全部句子复用这个 prompt。
wavs, sr = model.generate_voice_clone(
    text=spoken_text, voice_clone_prompt=prompt, **profile["generation"]
)
~~~

`processing.sentence_ending=exclamation` 表示把该句结束的句号换成感叹号来尝试引导韵律，不添加“开心地说”等会被读出的指令；屏幕字幕可保留原来的标点。`pitch_semitones=0` 表示不变调。

Base 不支持 CustomVoice 的 `speaker` / `instruct` 方式。候选名称为 Ono_Anna 时，注册层仍可使用用户选中的 Ono_Anna 录音作为 Base 的固定参考；不要悄悄退回逐句独立 CustomVoice 生成。参考录音与对应文字用于固定生成条件。即便 seed 相同，也按实际片段复听语调、节奏和衔接。

缓存键包含 profile_fingerprint、实际口播文本、随机种子及其他生成参数。项目记录声音来源；用户认可的具体片段仍用 locked_sha256 锁定并直接复用。已有批准文件的正文不因标点策略被静默修改或重新生成。

新视频至少复查术语、数字与连续句子的听感；以前认可的短片段不等于未来整片人工听音通过。个人录音、参考特征、本机配置、模型和缓存默认不进入可分享源码包，渲染包只需实际采用的逐句旁白；用户明确要求这些参考文件时按其范围交付。

## 旁白语速与局部重做

新制带配音工程把 `"narration_tempo": 1.5` 写入 `project.json`，`assets/starter-narrated/` 已预填。有效语速依次取本轮 `--speed`、工程 `narration_tempo`、当前 cue 的 `processing.tempo`，profile 也未填写时取 1.0。取值为 0.5–2 的有限倍数。历史 `narration_speed` 字段仅作旧工程记录；主动设置新字段才启用工程级覆盖。`1.5` 代表以原始合成录音的 1.5 倍速播放，CLI 覆盖只在当前合成生效。沿用本机 profile 原配置。

```sh
python3 "$SKILL/scripts/synthesize.py" "$PROJECT" --only CUE_ID --speed 1.25 --dry-run
python3 "$SKILL/scripts/synthesize.py" "$PROJECT" --only CUE_ID --speed 1.25
python3 "$SKILL/scripts/build_timeline.py" "$PROJECT/project.json"
```

成品缓存识别有效语速，与 profile 同速时兼容旧成品键。改速从匹配语音条件的原始 WAV 重新处理一次；仅有成品 WAV 时保留原件并重新合成原始音频。`locked_sha256` 校验通过就直接使用现有文件。修单句时指定 cue，比较修改前后的哈希并连同相邻句试听。字幕、动作、观察保持及音效各走其实际锚点，使用最终逐句 WAV 时长重建时间轴与 SRT。


## 降噪后处理

支持可选的 `processing.denoise: {"preset": "afftdn-hiss-v1"}`。仅对在本机注册文件里显式启用的 profile 生效，不改变其他声音。用户选择的参考音色、节奏和读音策略继续沿用。

预设来自 2026-10-30 的低微沙沙声修复试听：用户对约 26 秒的开场与核心网段落 B 反馈“好多了”，并要求后续复用。其滤镜为 `afftdn=nr=8:nf=-42:tn=0:gs=8`，48 kHz 单声道，预补 0.1 秒尾音、去除滤镜引入的 1200 样本（25 ms）延迟，截取原时长。试听人声与 A 配平；新句处理按整句 RMS 配平并限制峰值，具体增益按句计算，不照搬试听的增益数值。FFmpeg 版本改变时用短脉冲/真实句子复核延迟，不能默认所有滤镜都延迟 25 ms。

常规处理顺序为保留原始 WAV → 应用一次有效语速 → 降噪。采用下述边缘裁切预设时，在原始语速降噪，再裁切并变速。`.processing.json` 记录原始 WAV、各处理阶段与最终逐句 WAV 的哈希、有效语速和工具版本。处理失败时可用原始 WAV 重试，输出发布成功后才回写 cue 的路径。

手动处理**已变速**的已有句子时：

```sh
python3 "$SKILL/scripts/process_narration.py" source.wav clean-variant.wav
```

它不再变速，不覆盖源文件或已存在的输出。新生成原始文件在项目 `.local/tts-raw/` 中保留，分享包仍只含实际逐句成片旁白；个人参考录音和试听基准留在本机。个人基准文件及其 SHA256/反馈范围可记录于本机 profile 的 `denoise_review`，不写进通用 Skill。

这次认可覆盖上述 B 试听的降噪方向，不代表未来新句或整片人工听音通过。新片继续检查清晰度、齿音、收尾和连续听感；如果变闷或产生水声，保留原句并局部调整，不把参数成功执行当成音质通过。

## 边缘静音与 Saltline V11 旁白

要在同一参考音色上复用 Saltline V11 的人声处理顺序，可在单独的本机 profile 中采用以下 `processing` 项并保留该音色原来的读音设置：

```json
{
  "tempo": 1.5,
  "denoise": {"preset": "afftdn-hiss-v1"},
  "edge_trim": {"preset": "speech-edge-v1"},
  "mastering": {"preset": "speech-mobile-v1"}
}
```

逐句先在原始语速降噪，接着按 −43 dB、至少 0.17 秒检测静音。只裁切距端点 0.018 秒以内的边缘静音，保留句首 0.10 秒和句尾 0.16 秒；预算超过该句时长 40% 时保留全部边缘。句内停顿照常保留。裁切后应用一次有效语速，混合后的整条纯人声再走 [speech-mobile-v1](voice-mobile.md)。`edge_trim` 省略时沿用常规处理顺序及对应缓存。预设只记录处理条件，个人音色参考、路径和成片仍留在本机。

开启裁切时，`.processing.json` 的 `denoise.output_sha256` 对应降噪中间 WAV，`edge_trim.source_sha256` 对应实际裁切输入，顶层 `output_sha256` 对应最终逐句 WAV。使用原有降噪输入复测能重现 V11 的逐句 WAV，另生成的新语句仍需检查截头、尾字、衔接与手机外放听感。

## 可选讲述与母带预设

个人 profile 可保存 `delivery_style: "conversational-explainer-v1"` 及 `processing.mastering: {"preset": "speech-mobile-v1"}`。讲述标记指导 Agent 写短问句、转折与正常讲解，不直接传给 Qwen Base；不能声称模型支持额外 `instruct`。tempo 采用该用户实际选定值，不能对其他声音统一改速。

合成成功后，processing 与 delivery_style 写入新工程的 voice_profile。母带偏好参与声音条件指纹，合成阶段按配置逐句变速、降噪和裁切静音，整轨母带在渲染阶段执行。`render_project.py` 优先项目显式 `audio_mastering`（null 可关闭），否则读取工程内 voice_profile.processing.mastering；不在渲染已有工程时擅自读取本机新默认来重处理它。其他声音未配置时保留原行为。

详见 [手机人声方案](voice-mobile.md)。个人审批记录、媒体位置及录音仍只留在本机配置，不随 Skill 发布。

## 云端可选后端：`minimax-t2a-v2`

除本地 `qwen3-tts-base` 外，本机 `voices.json` 也支持登记 `backend: "minimax-t2a-v2"` 的 MiniMax 云端复刻音色 profile：

- **必填字段**：`backend`（`"minimax-t2a-v2"`）、`model`（如 `"speech-2.8-hd"`）、`voice_id`；可选 `base_url`（默认 `"https://api.minimaxi.com"`）、`secrets_file`（默认与 `voices.json` 同目录的 `secrets.env`）、`api_key_env` / `group_id_env` / `base_url_env`（默认 `MINIMAX_API_KEY` / `MINIMAX_GROUP_ID` / `MINIMAX_BASE_URL`）。
- **凭证隔离**：API Key 和 GroupId 必须只保存在环境变量或本机 `secrets.env` 中，严禁写入 `voices.json`、`project.json` 或源码包。
- **语速配合**：如果云端音色是用已经提速过的参考音频（如 1.3x）复刻的，profile 应设 `processing.tempo: 1.0`；新建工程使用该音色时不要套用 `narration_tempo: 1.5`（可省略或设为 `1.0`），避免二次叠加加速。
- **缓存与后处理**：`synthesize.py` 会将云端返回的音频统一转为标准单声道 `pcm_s16le` WAV 存入 `.local/tts-raw/`，继续复用现有缓存键、`--only`、`locked_sha256`、`speech-edge-v1` 与时间轴流水线。

## 免费离线草稿后端：`macos-say`（按需选用）

新工程默认直接采用本机 `default_profile`（如 `my-voice-minimax`）。仅当用户明确要求“先用免费草稿试配、终版再换回”时，才使用本机 `voices.json` 中配置的 `draft_profile`（如 `"draft-say"`，`backend: "macos-say"`，调用系统 `say -v Tingting -r 230`）：

- **字段说明**：`backend: "macos-say"`、`voice`（默认 `"Tingting"`）、`rate`（语速词/分钟，默认 `230`，合法范围 `80–450`）、`sample_rate`（默认 `24000`）。0 费用、0 本机 GPU 占用。
- **按需切换流程**：
  1. **草稿/改稿阶段**：用户要求时运行 `synthesize.py "$PROJECT" --profile draft`，生成 `draft-say` 音频并将工程 `voice_profile.id` 记为 `draft-say`。后续反复改稿、调时间轴不传 `--profile` 也会留在免费草稿音色上（注意**不要**为草稿音频写 `locked_sha256`）。
  2. **定稿出终版**：旁白与画面均确认后，显式运行 `synthesize.py "$PROJECT" --profile final`（或 `--profile my-voice-minimax`）一次性合成终版音色，再运行 `build_timeline.py` 按终版 WAV 实测时长重建时间轴与字幕，最后完成试听与 `final` 渲染。
