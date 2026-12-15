"""Mandarin Chinese (simplified characters).

Chinese is written without spaces, so slot phrases are written without
one too ("打开{app}"), which lets them match "打开微信".
"""

from kai.lang import LanguagePack

PACK = LanguagePack(
    code="zh",
    name="Chinese",
    intents={
        "media.play_pause": ("暂停", "播放", "继续播放", "暂停音乐", "播放音乐", "继续"),
        "media.next": ("下一首", "下一曲", "下一集", "跳过", "下一个"),
        "media.previous": ("上一首", "上一曲", "上一个"),
        "media.volume_up": ("调大音量", "音量调大", "大声点", "声音大一点"),
        "media.volume_down": ("调小音量", "音量调小", "小声点", "声音小一点"),
        "media.mute": ("静音", "取消静音"),
        "launcher.open": ("打开{app}", "启动{app}", "开启{app}"),
        "search.web": ("搜索{query}", "搜一下{query}", "查一下{query}"),
        "dictation.type": ("输入{text}",),
        "dictation.start": ("开始听写", "听写模式"),
        "dictation.stop": ("停止听写", "结束听写"),
        "reader.clipboard": ("读剪贴板", "朗读剪贴板", "读一下这个"),
        "reader.selection": ("读选中的文字", "朗读选中内容"),
        "reader.stop": ("停止朗读", "别说了", "安静"),
        "system.lock": ("锁屏", "锁定屏幕", "锁定电脑"),
        "system.screenshot": ("截图", "截屏", "截个图"),
        "system.time": ("现在几点", "现在几点了", "几点了"),
        "system.date": ("今天几号", "今天是几号", "今天星期几", "今天日期"),
    },
    filler_prefixes=("请帮我", "请", "帮我", "麻烦你", "你能"),
    filler_suffixes=("谢谢", "吧"),
    yes=("是", "是的", "对", "好", "好的", "可以", "行"),
    no=("不", "不是", "不用", "取消", "算了"),
    messages={
        "done": "好了。",
        "launcher.opening": "正在打开{name}",
        "search.searching": "正在搜索{query}",
        "dictation.on": "听写已开启。说“停止听写”结束。",
        "dictation.off": "听写已关闭。",
        "reader.empty": "剪贴板是空的。",
        "system.locking": "正在锁屏。",
        "system.screenshot": "截图已保存到{path}",
        "system.time": "现在是{time}。",
        "system.date": "今天是{month}{day}日，{weekday}。",
    },
    persona={
        "kai": {
            "unknown": "我不明白“{text}”是什么意思。",
            "error": "出错了：{error}",
            "greeting": "我是Kai，请吩咐。",
            "suggest": "你是说“{phrase}”吗？说“是”我就去做。",
            "never_mind": "好的，算了。",
            "acks": ("在呢？", "怎么了？", "请说。", "我在听。"),
        },
    },
    weekdays=("星期一", "星期二", "星期三", "星期四", "星期五", "星期六", "星期日"),
    months=tuple(f"{n}月" for n in range(1, 13)),
)
