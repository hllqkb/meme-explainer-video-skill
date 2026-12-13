# meme-explainer-video

这是一个给Claude Code用的skill，能把你手里的文档直接做成带字幕和配音的讲解视频。画面是表情包、网页截图加上大字，最后用开源项目HyperFrames把网页渲染成视频。因为在我自己电脑上跑渲染会卡得动不了，所以我把渲染放到GitHub Actions上去跑了。

## 一天改了五版

我拿自己写的一篇讲前端、后端和Agent往哪走的文档试手，一天之内出了五版。最开始我直接让AI找开源项目做视频，第一版出来就是文档页面自动滚动加字幕。第二版改成了深色卡片动画加AI念稿，我看完还是觉得不行，当场让它重新出。

这时候我算是反应过来了，不能让AI自己瞎琢磨。我让它先去看了一条点赞六万多的同类视频，老老实实读人家的字幕、截人家的画面，照着那个形式重做，做到每一两句话换一张图，底部配白字黑边字幕。

形式对了以后，第三版表情包看出了重复，而且背景平铺的全是我的名字。到了第四版，我要求所有表情包都不许重复，还截了十一张对得上文案的网页截图塞进去，让背景跟着画面变。第五版换了一种配音，成片大概六分半钟，有八十五个镜头。做完我还试了另一个开源项目OpenMontage的免费路线，出来只有黑底大字，没用上。群里朋友看完让我总结个skill，我干脆就整理出来开源了。

## 还有哪些地方不行

这套流程现在还有不少毛病。配音我前前后后试了三种AI声音，中间有一句念错了，是把音频转成文字和原稿比对才发现的。目前我对AI配音还是不满意，打算后面自己录，背景音乐也还没加进去。另外仓库里的示例图我只放了占位色块，大家拿去用的时候得自己找表情包，版权问题也要自己判断。最后再提醒一句，动手前千万先让AI去看一条高赞的同类视频把形式定下来，能少走很多弯路。


## 配音建议：自己录，或者在剪映里配

讲文档这类视频，建议配音自己录，或者进剪映用它自带的配音，背景音乐也在剪映里加。我试过的几种AI声音，放在这种讲观点的视频里听着都偏假，自己的声音更可信。

做法是先让这个skill出一版带字幕的画面，AI配音只当节奏参考。把画面导进剪映，对着底部的字幕录音，字幕就是提词器。录完把AI那条音轨删掉，在剪映的音频库里挑一条背景音乐，音量压到人声的一两成，再导出。

如果跟着字幕的节奏念不顺，就按自己的语速把整篇稿子录成一个音频，再让Claude按录音重新对画面和字幕的时间。

## 怎么用

把 skill 放进 Claude Code 的 skills 目录：

```bash
git clone https://github.com/hllqkb/meme-explainer-video-skill
cp -R meme-explainer-video-skill/skills/meme-explainer-video ~/.claude/skills/
```

然后对 Claude 说「把这篇文档做成讲解视频」，它会照 `SKILL.md` 的七步走。

想先看版式，不用装 skill 也行：

```bash
python3 skills/meme-explainer-video/scripts/build.py skills/meme-explainer-video/example
cd skills/meme-explainer-video/example && npx hyperframes@0.10.39 snapshot --frames 8
```

正式出片在 GitHub 上跑：fork 这个仓库，在 Actions 里手动运行 `render`，成片会挂在 release 上。

需要的东西：Python 3.10 以上、Node 22 以上、ffmpeg；配音用 edge-tts 的话再装 `pip install edge-tts`。

## 仓库里有什么

- `skills/meme-explainer-video/SKILL.md`：给 Claude 看的完整流程和踩过的坑
- `skills/meme-explainer-video/prompts/`：写口播稿、配画面的两份提示词
- `skills/meme-explainer-video/scripts/`：生成画面和字幕的脚本、页面模板、按段配音的脚本
- `skills/meme-explainer-video/example/`：一个 20 秒的示例，图是占位色块
- `MODELS.md`：每个环节用的模型和工具，以及试过没用上的

## 许可

代码 MIT。渲染用的 HyperFrames 是 Apache-2.0。表情包和截图不在仓库里，自己找的素材版权自己负责。
