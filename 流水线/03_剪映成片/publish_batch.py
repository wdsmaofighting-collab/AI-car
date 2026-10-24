# -*- coding: utf-8 -*-
"""
视频号批量定时发布脚本（W43/W44 成片，2026-10-17 用户授权；2026-10-24 复核口径）
用法：在 mac_computer_use_tool(plane="bu") cell 中 exec 本文件后调用
      results = run_batch(queue, dry=False)
运行环境：Mac 桌面浏览器（bu = seed_browser_use）
约定：声明原创必勾；含AI生成内容必勾；合集「9月汽车销售榜单」；发布页定时设置
"""
import time
import json

# ---------------------------------------------------------------- 发布队列
# date: 定时日期, time: 定时时间, 08 或 18 整点
QUEUE_W43 = [
    {"file": "W43_D01_插混SUV榜_9s配音.mov",        "date": "2026-10-22", "time": "08:00", "title": "9月插混SUV销量榜",
     "desc": "9月插混SUV销量榜刚出炉，冠军方程豹钛7 PHEV单月卖出1.4万台，势头很猛。\n图里前10我都标了名次涨跌，红箭头越多说明势头越足。\n预算内优先看名次靠前、箭头向上的，闭眼跟大部队走最稳。你的车排第几？评论区告诉我，下期出专门解读。\n#插混SUV #销量榜 #新能源 #购车指南 #汽车榜单 #方程豹 #比亚迪 #哈弗 #方程豹钛7"},
    {"file": "W43_D02_轿车总榜_9s配音.mov",        "date": "2026-10-20", "time": "08:00", "title": "9月轿车车型销量榜",
     "desc": "9月轿车车型销量榜刚出炉，冠军吉利银河星愿单月卖出4.4万台，势头很猛。\n图里前10我都标了名次涨跌，红箭头越多说明势头越足。\n预算内优先看名次靠前、箭头向上的，闭眼跟大部队走最稳。你的车排第几？评论区告诉我，下期出专门解读。\n#轿车 #销量榜 #购车指南 #汽车榜单 #汽车 #吉利银河 #比亚迪 #小米 #吉利银河星愿"},
    {"file": "W43_D02_纯电年度榜_9s配音.mov",       "date": "2026-10-20", "time": "18:00", "title": "2026年销量总榜",
     "desc": "2026年口径的销量榜来了，冠军吉利银河星愿卖出43.3万台。\n拉长周期看，头部车型的地位其实很稳，闭眼跟大部队走不容易错。\n10-15万预算闭眼上看前几名，20万以上重点看名次稳的。你更信单月还是长期数据？评论区说说。\n#年度榜 #纯电 #新能源 #购车指南 #汽车榜单 #吉利银河 #特斯拉 #五菱 #吉利银河星愿"},
    {"file": "W43_D03_30万轿车榜_9s配音.mov",       "date": "2026-10-21", "time": "08:00", "title": "30+万轿车销量榜",
     "desc": "预算30+万的朋友们看过来，9月这个价位的轿车销量榜我整理好了。\n冠军小米SU7卖了1.6万台，闭眼入基本不踩坑。\n第2、第3名分别是特斯拉Model 3和奔驰E级，预算卡得紧的建议重点看前5。\n预算内优先看名次靠前、箭头向上的，闭眼跟大部队走最稳。你在这个价位看中哪台？评论区聊聊。\n#30万+ #轿车 #购车指南 #汽车榜单 #汽车 #小米 #特斯拉 #奔驰 #小米SU7"},
    {"file": "W43_D03_SUV总榜_9s配音.mov",         "date": "2026-10-21", "time": "18:00", "title": "9月SUV车型销量榜",
     "desc": "9月SUV车型销量榜刚出炉，冠军特斯拉Model Y单月卖出5.0万台，势头很猛。\n图里前10我都标了名次涨跌，红箭头越多说明势头越足。\n预算内优先看名次靠前、箭头向上的，闭眼跟大部队走最稳。你的车排第几？评论区告诉我，下期出专门解读。\n#SUV #销量榜 #购车指南 #汽车榜单 #汽车 #特斯拉 #比亚迪 #零跑 #特斯拉ModelY"},
    {"file": "W43_D04_15-20万轿车榜_9s配音.mov",   "date": "2026-10-22", "time": "18:00", "title": "15到20万轿车销量榜",
     "desc": "预算15-20万的朋友们看过来，9月这个价位的轿车销量榜我整理好了。\n冠军丰田凯美瑞卖了1.3万台，闭眼入基本不踩坑。\n第2、第3名分别是大众迈腾和大众帕萨特，预算卡得紧的建议重点看前5。\n预算内优先看名次靠前、箭头向上的，闭眼跟大部队走最稳。你在这个价位看中哪台？评论区聊聊。\n#15到20万 #轿车 #购车指南 #汽车榜单 #汽车 #丰田 #大众 #丰田凯美瑞"},
    {"file": "W43_D05_纯电轿车10-15万榜_9s配音.mov", "date": "2026-10-23", "time": "08:00", "title": "10到15万纯电轿车销量榜",
     "desc": "预算10-15万的朋友们看过来，9月这个价位的纯电轿车销量榜我整理好了。\n冠军比亚迪海豚卖了1.7万台，闭眼入基本不踩坑。\n第2、第3名分别是firefly萤火虫和零跑B01，预算卡得紧的建议重点看前5。\n10-15万预算闭眼上看前几名，20万以上重点看名次稳的。你在这个价位看中哪台？评论区聊聊。\n#纯电轿车 #10到15万 #新能源 #购车指南 #汽车榜单 #比亚迪 #firefly萤火虫 #零跑 #比亚迪海豚"},
    {"file": "W43_D05_问界榜_9s配音.mov",          "date": "2026-10-23", "time": "18:00", "title": "问界9月销量榜",
     "desc": "问界9月战报来了，全系一共卖出2.3万台。\n扛把子的三款是：问界M9（1.0万台）、问界M6（8,651台）、问界M7（2,400台）。\n想买问界的朋友，优先看销量高的这几款，市场验证过的更稳。\n预算内优先看名次靠前、箭头向上的，闭眼跟大部队走最稳。你是问界车主吗？评论区报个到。\n#问界 #销量战报 #新能源 #汽车榜单 #汽车 #AITO问界 #问界M9"},
    {"file": "W43_D06_纯电SUV榜_9s配音.mov",       "date": "2026-10-24", "time": "08:00", "title": "9月纯电SUV销量榜",
     "desc": "9月纯电SUV销量榜刚出炉，冠军特斯拉Model Y单月卖出5.0万台，势头很猛。\n图里前10我都标了名次涨跌，红箭头越多说明势头越足。\n10-15万预算闭眼上看前几名，20万以上重点看名次稳的。你的车排第几？评论区告诉我，下期出专门解读。\n#纯电SUV #新能源 #销量榜 #购车指南 #汽车榜单 #特斯拉 #比亚迪 #零跑 #特斯拉ModelY"},
    {"file": "W43_D06_吉利银河榜_9s配音.mov",      "date": "2026-10-24", "time": "18:00", "title": "吉利银河9月销量榜",
     "desc": "吉利银河9月战报来了，全系一共卖出8.3万台。\n扛把子的三款是：吉利银河星愿（4.4万台）、银河TT（6,894台）、银河M7（5,037台）。\n想买吉利银河的朋友，优先看销量高的这几款，市场验证过的更稳。\n预算内优先看名次靠前、箭头向上的，闭眼跟大部队走最稳。你是吉利银河车主吗？评论区报个到。\n#品牌战报 #销量 #汽车榜单 #汽车 #购车指南 #吉利银河 #吉利银河星愿"},
    {"file": "W43_D07_大众榜_9s配音.mov",          "date": "2026-10-25", "time": "08:00", "title": "大众9月销量榜",
     "desc": "大众9月战报来了，全系一共卖出8.9万台。\n扛把子的三款是：大众朗逸（1.4万台）、大众途观L（1.3万台）、大众探岳（1.1万台）。\n想买大众的朋友，优先看销量高的这几款，市场验证过的更稳。\n预算内优先看名次靠前、箭头向上的，闭眼跟大部队走最稳。你是大众车主吗？评论区报个到。\n#大众 #销量战报 #汽车榜单 #汽车 #购车指南 #大众朗逸"},
    {"file": "W43_D07_黑马车型榜_9s配音.mov",      "date": "2026-10-25", "time": "18:00", "title": "9月销量黑马榜",
     "desc": "9月这几款车排名飙升，是真正的黑马：\n第1名 奔腾小马：从第100冲到第24（↑76）\n第2名 大唐EV：从第61冲到第30（↑31）\n第3名 长城大狗：从第80冲到第49（↑31）\n第4名 零跑A05：从第52冲到第26（↑26）\n第5名 小鹏MONA L03：从第50冲到第25（↑25）\n黑马往往意味着新款/降价/口碑发酵，想抄底的朋友可以重点盯。你看好哪匹黑马？评论区押注。\n#销量黑马 #暴涨 #购车指南 #汽车榜单 #汽车 #奔腾 #比亚迪 #哈弗 #奔腾小马"},
]

QUEUE_W44 = [
    {"file": "2026-W44_D01_纯电SUV15-20万榜_9s配音.mov", "date": "2026-10-26", "time": "08:00", "title": "15到20万纯电SUV销量榜",
     "desc": "预算15-20万的朋友们看过来，9月这个价位的纯电SUV销量榜我整理好了。\n冠军方程豹钛7 EV卖了1.4万台，闭眼入基本不踩坑。\n第2、第3名分别是比亚迪海狮06EV和比亚迪宋Ultra EV，预算卡得紧的建议重点看前5。\n10-15万预算闭眼上看前几名，20万以上重点看名次稳的。你在这个价位看中哪台？评论区聊聊。\n#纯电SUV #15到20万 #新能源 #购车指南 #汽车榜单 #方程豹 #比亚迪 #方程豹钛7"},
    {"file": "2026-W44_D01_纯电轿车5-10万榜_9s配音.mov", "date": "2026-10-26", "time": "18:00", "title": "5到10万纯电轿车销量榜",
     "desc": "预算5-10万的朋友们看过来，9月这个价位的纯电轿车销量榜我整理好了。\n冠军吉利银河星愿卖了4.4万台，闭眼入基本不踩坑。\n第2、第3名分别是比亚迪海豚和五菱汽车缤果Pro，预算卡得紧的建议重点看前5。\n10-15万预算闭眼上看前几名，20万以上重点看名次稳的。你在这个价位看中哪台？评论区聊聊。\n#纯电轿车 #5到10万 #新能源 #购车指南 #汽车榜单 #吉利银河 #比亚迪 #五菱 #吉利银河星愿"},
    {"file": "2026-W44_D02_插混SUV10-15万榜_9s配音.mov", "date": "2026-10-27", "time": "08:00", "title": "10到15万插混SUV销量榜",
     "desc": "预算10-15万的朋友们看过来，9月这个价位的插混SUV销量榜我整理好了。\n冠军比亚迪宋Pro DM卖了1.3万台，闭眼入基本不踩坑。\n第2、第3名分别是比亚迪宋Ultra DM和比亚迪海狮05DM，预算卡得紧的建议重点看前5。\n预算内优先看名次靠前、箭头向上的，闭眼跟大部队走最稳。你在这个价位看中哪台？评论区聊聊。\n#插混SUV #10到15万 #新能源 #购车指南 #汽车榜单 #比亚迪 #比亚迪宋Pro"},
    {"file": "2026-W44_D02_燃油轿车5-10万榜_9s配音.mov", "date": "2026-10-27", "time": "18:00", "title": "5到10万燃油轿车销量榜",
     "desc": "预算5-10万的朋友们看过来，9月这个价位的燃油轿车销量榜我整理好了。\n冠军大众朗逸卖了1.4万台，闭眼入基本不踩坑。\n第2、第3名分别是大众速腾和丰田卡罗拉，预算卡得紧的建议重点看前5。\n燃油车尽量选销量高的，保值率和维修网点都更有保障。你在这个价位看中哪台？评论区聊聊。\n#燃油轿车 #5到10万 #家用车 #购车指南 #汽车榜单 #大众 #丰田 #大众朗逸"},
    {"file": "2026-W44_D03_插混轿车20-30万榜_9s配音.mov", "date": "2026-10-28", "time": "08:00", "title": "20到30万插混轿车销量榜",
     "desc": "预算20-30万的朋友们看过来，9月这个价位的插混轿车销量榜我整理好了。\n冠军奇瑞风云风云A9L卖了1,176台，闭眼入基本不踩坑。\n第2、第3名分别是比亚迪汉DM和岚图追光L，预算卡得紧的建议重点看前5。\n预算内优先看名次靠前、箭头向上的，闭眼跟大部队走最稳。你在这个价位看中哪台？评论区聊聊。\n#插混轿车 #20到30万 #新能源 #购车指南 #汽车榜单 #奇瑞风云 #比亚迪 #岚图 #奇瑞风云风云A9L"},
    {"file": "2026-W44_D03_全车型榜_9s配音.mov",      "date": "2026-10-28", "time": "18:00", "title": "2026年销量总榜",
     "desc": "2026年口径的销量榜来了，冠军吉利银河星愿卖出43.3万台。\n拉长周期看，头部车型的地位其实很稳，闭眼跟大部队走不容易错。\n预算内优先看名次靠前、箭头向上的，闭眼跟大部队走最稳。你更信单月还是长期数据？评论区说说。\n#年度榜单 #全车型 #购车指南 #汽车榜单 #汽车 #吉利银河 #特斯拉 #五菱 #吉利银河星愿"},
    {"file": "2026-W44_D04_丰田榜_9s配音.mov",        "date": "2026-10-29", "time": "08:00", "title": "丰田9月销量榜",
     "desc": "丰田9月战报来了，全系一共卖出11.1万台。\n扛把子的三款是：丰田卡罗拉锐放（1.7万台）、丰田RAV4荣放（1.7万台）、丰田凯美瑞（1.3万台）。\n想买丰田的朋友，优先看销量高的这几款，市场验证过的更稳。\n预算内优先看名次靠前、箭头向上的，闭眼跟大部队走最稳。你是丰田车主吗？评论区报个到。\n#丰田 #销量战报 #合资车 #汽车榜单 #汽车 #丰田卡罗拉锐放"},
    {"file": "2026-W44_D04_纯电SUV榜_9s配音.mov",     "date": "2026-10-29", "time": "18:00", "title": "近半年销量总榜",
     "desc": "近半年口径的销量榜来了，冠军特斯拉Model Y卖出19.5万台。\n拉长周期看，头部车型的地位其实很稳，闭眼跟大部队走不容易错。\n10-15万预算闭眼上看前几名，20万以上重点看名次稳的。你更信单月还是长期数据？评论区说说。\n#近半年 #纯电SUV #新能源 #购车指南 #汽车榜单 #特斯拉 #零跑 #比亚迪 #特斯拉ModelY"},
    {"file": "2026-W44_D05_纯电轿车20-30万榜_9s配音.mov", "date": "2026-10-30", "time": "08:00", "title": "20到30万纯电轿车销量榜",
     "desc": "预算20-30万的朋友们看过来，9月这个价位的纯电轿车销量榜我整理好了。\n冠军小米SU7卖了1.6万台，闭眼入基本不踩坑。\n第2、第3名分别是特斯拉Model 3和比亚迪海豹08EV，预算卡得紧的建议重点看前5。\n10-15万预算闭眼上看前几名，20万以上重点看名次稳的。你在这个价位看中哪台？评论区聊聊。\n#纯电轿车 #20到30万 #新能源 #购车指南 #汽车榜单 #小米 #特斯拉 #比亚迪 #小米SU7"},
    {"file": "2026-W44_D05_燃油SUV20-30万榜_9s配音.mov", "date": "2026-10-30", "time": "18:00", "title": "20到30万燃油SUV销量榜",
     "desc": "预算20-30万的朋友们看过来，9月这个价位的燃油SUV销量榜我整理好了。\n冠军丰田RAV4荣放卖了1.7万台，闭眼入基本不踩坑。\n第2、第3名分别是大众探岳和本田CR-V，预算卡得紧的建议重点看前5。\n燃油车尽量选销量高的，保值率和维修网点都更有保障。你在这个价位看中哪台？评论区聊聊。\n#燃油SUV #20到30万 #家用车 #购车指南 #汽车榜单 #丰田 #大众 #本田 #丰田RAV4荣放"},
    {"file": "2026-W44_D06_插混SUV15-20万榜_9s配音.mov", "date": "2026-10-31", "time": "08:00", "title": "15到20万插混SUV销量榜",
     "desc": "预算15-20万的朋友们看过来，9月这个价位的插混SUV销量榜我整理好了。\n冠军方程豹钛7 PHEV卖了1.4万台，闭眼入基本不踩坑。\n第2、第3名分别是比亚迪宋Ultra DM和华境S，预算卡得紧的建议重点看前5。\n预算内优先看名次靠前、箭头向上的，闭眼跟大部队走最稳。你在这个价位看中哪台？评论区聊聊。\n#插混SUV #15到20万 #新能源 #购车指南 #汽车榜单 #方程豹 #比亚迪 #华境 #方程豹钛7"},
    {"file": "2026-W44_D06_理想榜_9s配音.mov",        "date": "2026-10-31", "time": "18:00", "title": "理想9月销量榜",
     "desc": "理想9月战报来了，全系一共卖出3.2万台。\n扛把子的三款是：理想L6（1.1万台）、理想i6（7,379台）、理想L8（4,924台）。\n想买理想的朋友，优先看销量高的这几款，市场验证过的更稳。\n预算内优先看名次靠前、箭头向上的，闭眼跟大部队走最稳。你是理想车主吗？评论区报个到。\n#理想 #销量战报 #新能源 #汽车榜单 #汽车 #理想L6"},
    {"file": "2026-W44_D07_燃油轿车20-30万榜_9s配音.mov", "date": "2026-11-01", "time": "08:00", "title": "20到30万燃油轿车销量榜",
     "desc": "预算20-30万的朋友们看过来，9月这个价位的燃油轿车销量榜我整理好了。\n冠军丰田凯美瑞卖了1.3万台，闭眼入基本不踩坑。\n第2、第3名分别是大众迈腾和大众帕萨特，预算卡得紧的建议重点看前5。\n燃油车尽量选销量高的，保值率和维修网点都更有保障。你在这个价位看中哪台？评论区聊聊。\n#燃油轿车 #20到30万 #家用车 #购车指南 #汽车榜单 #丰田 #大众 #丰田凯美瑞"},
    {"file": "2026-W44_D07_吉利榜_9s配音.mov",        "date": "2026-11-01", "time": "18:00", "title": "吉利9月销量榜",
     "desc": "吉利9月战报来了，全系一共卖出5.3万台。\n扛把子的三款是：吉利汽车星越L（1.3万台）、吉利汽车博越L（1.2万台）、吉利汽车缤越（1.1万台）。\n想买吉利的朋友，优先看销量高的这几款，市场验证过的更稳。\n预算内优先看名次靠前、箭头向上的，闭眼跟大部队走最稳。你是吉利车主吗？评论区报个到。\n#吉利 #销量战报 #国产车 #汽车榜单 #汽车 #吉利星越L"},
    {"file": "2026-W44_D08_长安榜_9s配音.mov",        "date": "2026-11-02", "time": "08:00", "title": "长安9月销量榜",
     "desc": "长安9月战报来了，全系一共卖出2.0万台。\n扛把子的三款是：长安逸动（5,302台）、长安CS75 PLUS（5,217台）、长安CS55 PLUS（3,053台）。\n想买长安的朋友，优先看销量高的这几款，市场验证过的更稳。\n预算内优先看名次靠前、箭头向上的，闭眼跟大部队走最稳。你是长安车主吗？评论区报个到。\n#长安 #销量战报 #国产车 #汽车榜单 #汽车 #长安逸动"},
    {"file": "2026-W44_D08_插混SUV榜_9s配音.mov",     "date": "2026-11-02", "time": "18:00", "title": "9月插混SUV销量榜",
     "desc": "9月插混SUV销量榜刚出炉，冠军方程豹钛7 PHEV单月卖出1.4万台，势头很猛。\n图里前10我都标了名次涨跌，红箭头越多说明势头越足。\n预算内优先看名次靠前、箭头向上的，闭眼跟大部队走最稳。你的车排第几？评论区告诉我，下期出专门解读。\n#插混SUV #销量榜 #新能源 #购车指南 #汽车榜单 #方程豹 #比亚迪 #哈弗 #方程豹钛7"},
]

VIDEO_DIR = "/Users/peace/Desktop/money/AI评车/流水线/周交付物"
ALBUM = "9月汽车销售榜单"


def _js(doc_expr):
    """执行一段 JS 表达式（自动注入 wujie doc），返回文本。"""
    js = "(() => { const w = document.querySelector('wujie-app'); const doc = (w && w.shadowRoot) ? w.shadowRoot : document; try { " + doc_expr + " } catch(e) { return 'ERR:' + e.message; } })()"
    return bu.js(js)


def close_unsaved_dialog():
    r = _js("const b = Array.from(doc.querySelectorAll('button')).find(x => (x.textContent||'').trim() === '不保存'); if (b) { ['pointerdown','mousedown','mouseup','click'].forEach(ev => b.dispatchEvent(new MouseEvent(ev, {bubbles:true,cancelable:true,view:window}))); return 'closed'; } return 'none';")
    return r


def upload_video(abs_path):
    r = _js("let inp = document.querySelector('input[type=file]'); const w = document.querySelector('wujie-app'); const sdoc = (w && w.shadowRoot) ? w.shadowRoot : document; if (!inp) inp = sdoc.querySelector('input[type=file]'); if (!inp) return 'no-input'; inp.setAttribute('id','jy-upload-input'); inp.setAttribute('style','position:fixed;left:10px;top:10px;z-index:99999;opacity:0;'); try { if (inp.getRootNode() !== document) document.body.appendChild(inp); } catch(e) {} return document.getElementById('jy-upload-input') ? 'ok' : 'fail';")
    if r != 'ok':
        return r
    up_ok = False
    try:
        bu.upload_file('input[type=file]', abs_path)
        up_ok = True
    except Exception:
        try:
            bu.upload_file('#jy-upload-input', abs_path)
            up_ok = True
        except Exception as e:
            return 'upload-err:' + str(e)[:50]
    if not up_ok:
        return 'upload-noop'
    # 轮询等待表单出现
    for _ in range(40):
        time.sleep(2)
        st = _js("const i = Array.from(doc.querySelectorAll('input')).find(x => (x.getAttribute('placeholder')||'').indexOf('短标题') >= 0); return i ? 'form-ready' : 'wait';")
        if st == 'form-ready':
            return 'uploaded'
    return 'upload-timeout'


def fill_title(title):
    r = _js("const inp = Array.from(doc.querySelectorAll('input')).find(i => (i.getAttribute('placeholder')||'').indexOf('短标题') >= 0); if (!inp) return 'no-input'; const s = Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype, 'value').set; s.call(inp, %r); inp.dispatchEvent(new Event('input',{bubbles:true})); inp.dispatchEvent(new Event('change',{bubbles:true})); return inp.value;" % title)
    return r


def fill_desc(desc):
    r = _js("const ed = doc.querySelector('.post-desc-box .input-editor, [class*=desc] [contenteditable=\"true\"]'); if (!ed) return 'no-editor'; ed.focus(); document.execCommand('insertText', false, %r); return 'ok';" % desc)
    return r


def select_album(album):
    _js("const d = doc.querySelector('.post-album-display'); if (!d) return 'no-display'; ['pointerdown','mousedown','mouseup','click'].forEach(ev => d.dispatchEvent(new MouseEvent(ev,{bubbles:true,cancelable:true,view:window}))); return 'open';")
    time.sleep(1)
    r = _js("const o = Array.from(doc.querySelectorAll('.option-item')).find(x => (x.textContent||'').indexOf(%r) >= 0); if (!o) return 'no-option'; ['pointerdown','mousedown','mouseup','click'].forEach(ev => o.dispatchEvent(new MouseEvent(ev,{bubbles:true,cancelable:true,view:window}))); return 'ok';" % album)
    return r


def select_ai_mark():
    _js("const s = doc.querySelector('.mark-tag-select'); if (!s) return 'no-select'; ['pointerdown','mousedown','mouseup','click'].forEach(ev => s.dispatchEvent(new MouseEvent(ev,{bubbles:true,cancelable:true,view:window}))); return 'open';")
    time.sleep(1)
    r = _js("const o = Array.from(doc.querySelectorAll('.mark-tag-option')).find(x => x.offsetParent && (x.textContent||'').indexOf('含AI生成内容') >= 0); if (!o) return 'no-option'; ['pointerdown','mousedown','mouseup','click'].forEach(ev => o.dispatchEvent(new MouseEvent(ev,{bubbles:true,cancelable:true,view:window}))); return 'ok';")
    return r


def select_original():
    """声明原创（必勾，2026-10-24 铁律）：
    发布页点「声明原创」开关 → 弹窗勾选协议复选框 → 确认。"""
    # 1 发布页找「声明原创」可点元素
    r = _js("const els = Array.from(doc.querySelectorAll('div,span,label,button,[class*=original],[class*=copyright]')).filter(x => x.offsetParent && (x.textContent||'').trim().indexOf('声明原创') >= 0 && (x.textContent||'').trim().length <= 12); if (!els.length) return 'no-switch'; const el = els[els.length-1]; ['pointerdown','mousedown','mouseup','click'].forEach(ev => el.dispatchEvent(new MouseEvent(ev,{bubbles:true,cancelable:true,view:window}))); return 'clicked';")
    if r != 'clicked':
        return r
    time.sleep(1.5)
    # 2 弹窗勾选协议复选框
    r2 = _js("const dl = doc.querySelector('.weui-desktop-dialog, .intercept-original-dialog, [class*=dialog]'); if (!dl) return 'no-dialog'; const cb = Array.from(dl.querySelectorAll('input[type=checkbox], .weui-desktop-form__checkbox')).filter(x => x.offsetParent); if (!cb.length) return 'no-checkbox'; const s = Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype, 'value'); cb[0].checked = true; cb[0].dispatchEvent(new Event('change',{bubbles:true})); ['pointerdown','mousedown','mouseup','click'].forEach(ev => (cb[0].parentElement||cb[0]).dispatchEvent(new MouseEvent(ev,{bubbles:true,cancelable:true,view:window}))); return 'checked';")
    time.sleep(0.8)
    # 3 点弹窗确认（「声明原创」按钮，文本短于12字）
    r3 = _js("const dl = doc.querySelector('.weui-desktop-dialog, .intercept-original-dialog, [class*=dialog]'); if (!dl) return 'no-dialog2'; const bn = Array.from(dl.querySelectorAll('button')).find(x => x.offsetParent && (x.textContent||'').trim() === '声明原创'); if (!bn) return 'no-confirm'; ['pointerdown','mousedown','mouseup','click'].forEach(ev => bn.dispatchEvent(new MouseEvent(ev,{bubbles:true,cancelable:true,view:window}))); return 'ok';")
    return r3


def set_schedule(date_str, time_str):
    """date_str: 2026-10-19, time_str: 18:00。
    发布页 Vue 组件只响应真实鼠标事件：
      - 打开日历面板 = 真实坐标点击「发表时间」输入框（切定时后该输入框才出现）
      - 翻月/选日 = td/箭头 getBoundingClientRect 换算 0-1000 坐标后 bu.click_xy 真实点击
      - 选时分 = JS dispatchEvent 点击 li（实证有效，比坐标点击稳）
    返回输入框最终值用于校验。
    """
    month_part = date_str[5:7]
    day_part = date_str[8:10]
    hour_part = time_str[:2]
    min_part = time_str[3:5]

    # 1 切定时（如已定时则跳过）
    _js("const w2 = doc.querySelector('.post-time-wrap'); if (!w2) return 'no'; const h = Array.from(w2.querySelectorAll('div,span,label,[class*=radio]')).find(c => (c.textContent||'').trim() === '定时'); if (h) ['pointerdown','mousedown','mouseup','click'].forEach(ev => h.dispatchEvent(new MouseEvent(ev,{bubbles:true,cancelable:true,view:window}))); return 'ok';")
    time.sleep(1.5)

    # 2 点击「发表时间」输入框打开日历面板（关键：不点不渲染）
    r_open = _js("const ins = Array.from(doc.querySelectorAll('input.weui-desktop-form__input')); const di = ins.find(i => (i.value||'').indexOf('20') >= 0); if (!di) return 'no-input'; const rc = di.getBoundingClientRect(); if (rc.width < 5) return 'hidden'; return JSON.stringify({x: Math.round(rc.x+rc.width/2), y: Math.round(rc.y+rc.height/2), vw: window.innerWidth, vh: window.innerHeight});")
    if r_open.startswith('{'):
        p = json.loads(r_open)
        bu.click_xy(int(p['x']/p['vw']*1000), int(p['y']/p['vh']*1000))
        time.sleep(1.5)
    else:
        return 'open-fail:' + r_open

    # 3 翻月：label 形如 "2026年10月"，目标月份不在则点右箭头翻月
    def _label():
        return _js("const pk = doc.querySelector('.weui-desktop-picker__date'); if (!pk) return 'no-picker'; const ls = pk.querySelectorAll('.weui-desktop-picker__panel__label'); let label = pk.querySelector('.weui-desktop-picker__panel__label'); if (label && label.textContent.trim().indexOf('月') < 0) label = ls[ls.length-1]; if (!label) return 'no-label'; const rc = label.getBoundingClientRect(); if (rc.width < 5) return 'hidden'; return (label.textContent||'').trim();")
    label_txt = _label()
    if label_txt in ('no-picker', 'no-label', 'hidden'):
        return 'month-fail:' + label_txt
    month_key = str(int(month_part)) + '月'
    for _ in range(2):
        if month_key in label_txt.replace(' ', ''):
            break
        r_turn = _js("const pk = doc.querySelector('.weui-desktop-picker__date'); if (!pk) return 'no'; const rb = pk.querySelector('.weui-desktop-btn__icon__right'); if (!rb) return 'no-arrow'; const rc = rb.getBoundingClientRect(); if (rc.width < 5) return 'small'; return JSON.stringify({x: Math.round(rc.x+rc.width/2), y: Math.round(rc.y+rc.height/2), vw: window.innerWidth, vh: window.innerHeight});")
        if r_turn.startswith('{'):
            pt = json.loads(r_turn)
            bu.click_xy(int(pt['x']/pt['vw']*1000), int(pt['y']/pt['vh']*1000))
            time.sleep(1.2)
            label_txt = _label()
        else:
            return 'turn-fail:' + r_turn

    # 4 选日：真实坐标点击 td
    r2 = _js("const pk2 = doc.querySelector('.weui-desktop-picker__date'); if (!pk2) return 'no'; const td = Array.from(pk2.querySelectorAll('td')).find(c => (c.textContent||'').trim() === %r); if (!td) return 'no-day'; const rc = td.getBoundingClientRect(); if (rc.width < 5) return 'small'; return JSON.stringify({x: Math.round(rc.x+rc.width/2), y: Math.round(rc.y+rc.height/2), vw: window.innerWidth, vh: window.innerHeight});" % day_part)
    if r2.startswith('{'):
        p2 = json.loads(r2)
        bu.click_xy(int(p2['x']/p2['vw']*1000), int(p2['y']/p2['vh']*1000))
    else:
        return 'day-fail:' + r2
    time.sleep(1.2)

    # 5 点击时间文本展开时分面板（真实坐标）
    r_t = _js("const dd = doc.querySelector('.weui-desktop-picker__dd'); if (!dd) return 'no-dd'; const tm = dd.querySelector('.weui-desktop-picker__time'); if (!tm) return 'no-time'; const rc = tm.getBoundingClientRect(); if (rc.width < 5) return 'small'; return JSON.stringify({x: Math.round(rc.x+rc.width/2), y: Math.round(rc.y+rc.height/2), vw: window.innerWidth, vh: window.innerHeight});")
    if r_t.startswith('{'):
        pt = json.loads(r_t)
        bu.click_xy(int(pt['x']/pt['vw']*1000), int(pt['y']/pt['vh']*1000))
        time.sleep(1.2)
    else:
        return 'time-open-fail:' + r_t

    # 6 选时分：JS dispatch li（实证有效）
    r3 = _js("const ddt = doc.querySelector('.weui-desktop-picker__dd__time'); if (!ddt) return 'no-time-dd'; const ps = ddt.querySelectorAll('.weui-desktop-picker__time__panel'); if (!ps.length) return 'no-panels'; const hl = Array.from(ps[0].querySelectorAll('li')).find(x => (x.textContent||'').trim() === %r); if (!hl) return 'no-hour'; const ml = Array.from(ps[1].querySelectorAll('li')).find(x => (x.textContent||'').trim() === %r); if (!ml) return 'no-min'; ['mousedown','mouseup','click'].forEach(ev => hl.dispatchEvent(new MouseEvent(ev,{bubbles:true,cancelable:true,view:window}))); ['mousedown','mouseup','click'].forEach(ev => ml.dispatchEvent(new MouseEvent(ev,{bubbles:true,cancelable:true,view:window}))); return 'ok';" % (hour_part, min_part))
    if r3 != 'ok':
        return 'time-fail:' + r3
    time.sleep(1)

    # 7 关闭面板
    bu.click_xy(150, 200)
    time.sleep(1.5)
    # 8 验证
    r4 = _js("const ins = Array.from(doc.querySelectorAll('input.weui-desktop-form__input')); const di = ins.find(i => (i.value||'').indexOf('20') >= 0); return di ? di.value : 'no-val';")
    return r4


def _click_publish_button():
    """滚动到发表按钮并点击，坐标点击 + JS dispatch 双保险，轮询弹窗出现。"""
    _js("const b = Array.from(doc.querySelectorAll('button')).find(x => (x.textContent||'').trim() === '发表' && x.offsetParent); if (!b) return 'no-btn'; b.scrollIntoView({block:'center',inline:'center'}); return 'scrolled';")
    time.sleep(1)
    clicked = False
    for _ in range(6):
        r = _js("const b2 = Array.from(doc.querySelectorAll('button')).find(x => (x.textContent||'').trim() === '发表' && x.offsetParent); if (!b2) return 'no-btn'; const rc = b2.getBoundingClientRect(); if (rc.width < 5) return 'small'; return JSON.stringify({x: Math.round(rc.x+rc.width/2), y: Math.round(rc.y+rc.height/2), vw: window.innerWidth, vh: window.innerHeight});")
        if r.startswith('{'):
            p = json.loads(r)
            cx = int(p['x'] / p['vw'] * 1000)
            cy = int(p['y'] / p['vh'] * 1000)
            if 0 <= cx <= 1000 and 0 <= cy <= 1000:
                bu.click_xy(cx, cy)
                clicked = True
                break
        time.sleep(1)
    if not clicked:
        _js("const b3 = Array.from(doc.querySelectorAll('button')).find(x => (x.textContent||'').trim() === '发表' && x.offsetParent); if (b3) { ['pointerdown','mousedown','mouseup','click'].forEach(ev => b3.dispatchEvent(new MouseEvent(ev,{bubbles:true,cancelable:true,view:window}))); return 'js-dispatch'; } return 'no-btn';")
    # 轮询弹窗出现
    for _ in range(10):
        time.sleep(1.5)
        st = _js("const wrp = doc.querySelector('.intercept-original-dialog .weui-desktop-dialog__wrp'); return wrp && wrp.style.display !== 'none' ? 'dialog-open' : 'wait';")
        if st == 'dialog-open':
            return 'dialog-open'
        # 若还没开，补一次 JS dispatch（Vue 可能只认真实点击，但兜底无害）
        if _ == 3:
            _js("const b4 = Array.from(doc.querySelectorAll('button')).find(x => (x.textContent||'').trim() === '发表' && x.offsetParent); if (b4) { ['pointerdown','mousedown','mouseup','click'].forEach(ev => b4.dispatchEvent(new MouseEvent(ev,{bubbles:true,cancelable:true,view:window}))); } return 'retry';")
    return 'no-dialog'


def publish_and_confirm():
    st = _click_publish_button()
    # 弹窗出现后，用 JS dispatchEvent 点击「声明原创」确认（2026-10-24 铁律：声明原创必勾；
    # 旧逻辑点「直接发表」= 未声明原创，已按铁律废弃）
    for _ in range(10):
        time.sleep(1.2)
        r2 = _js("const dl = doc.querySelector('.intercept-original-dialog'); if (!dl) return 'no-dialog'; const bn = Array.from(dl.querySelectorAll('button')).find(x => (x.textContent||'').trim() === '声明原创' || (x.textContent||'').trim() === '确认'); if (!bn) return 'no-btn'; ['pointerdown','mousedown','mouseup','click'].forEach(ev => bn.dispatchEvent(new MouseEvent(ev,{bubbles:true,cancelable:true,view:window}))); return 'js-clicked';")
        if r2 == 'js-clicked':
            break
    # 等待跳转列表页
    for _ in range(14):
        time.sleep(3)
        url = bu.page_info().get('url', '')
        if '/post/list' in url:
            return url
    return bu.page_info().get('url', '')


def publish_one(item, dry=False):
    """发布单条，返回状态 dict。"""
    title = item['title']
    desc = item['desc']
    date_str = item['date']
    time_str = item['time']
    rel = item['file']
    wk = item.get('week', 'W43')
    vid_dir = VIDEO_DIR + ("/2026-W43_汇总/3_视频/直接发布版" if wk == 'W43' else "/2026-W44_汇总/3_视频/直接发布版")
    path = vid_dir + "/" + rel
    result = {"file": rel, "status": "start"}
    try:
        # 0 进入发布页
        bu.navigate("https://channels.weixin.qq.com/platform/post/create")
        bu.wait_for_load(timeout=15)
        time.sleep(3)
        close_unsaved_dialog()
        time.sleep(1)
        # 1 上传
        up = upload_video(path)
        if up != 'uploaded':
            result['status'] = 'upload-fail:' + up
            return result
        # 2 标题
        t = fill_title(title)
        time.sleep(0.5)
        # 3 描述
        d = fill_desc(desc)
        time.sleep(0.5)
        # 4 合集
        a = select_album(ALBUM)
        time.sleep(0.8)
        # 5 标注
        m = select_ai_mark()
        time.sleep(0.8)
        # 5.5 声明原创（铁律必勾）
        o = select_original()
        time.sleep(0.8)
        # 6 定时
        sched = set_schedule(date_str, time_str)
        # 7 发表
        url = publish_and_confirm()
        ok = '/post/list' in url
        result.update({"status": 'done' if ok else 'url:' + url, "schedule": sched, "title": t, "desc": d, "album": a, "mark": m, "original": o})
        return result
    except Exception as e:
        result['status'] = 'EXC:' + str(e)[:80]
        return result


def run_batch(items, dry=False):
    results = []
    for it in items:
        r = publish_one(it, dry=dry)
        results.append(r)
        print(json.dumps(r, ensure_ascii=False))
    return results
