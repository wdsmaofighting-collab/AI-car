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
    {"file": "W44_D01_增程SUV榜_9s配音.mov",         "date": "2026-10-26", "time": "08:00", "title": "增程SUV销量榜",
     "desc": "9月增程SUV销量榜来了，冠军理想L6卖了1.1万台，断层领跑，闭眼入基本不踩坑。\n第2、第3名分别是小米澎程N70（7,147台）和小米澎程N90（5,297台），想买增程SUV的建议重点看前5。\n预算内优先看名次靠前、箭头向上的，闭眼跟大部队走最稳。你在这个领域看中哪台？评论区聊聊。\n#增程SUV #9月销量 #新能源 #汽车榜单 #理想汽车 #理想L6"},
    {"file": "W44_D01_纯电轿车5-10万榜_9s配音.mov",  "date": "2026-10-26", "time": "18:00", "title": "5到10万纯电轿车销量榜",
     "desc": "预算5-10万的朋友们看过来，9月这个价位的纯电轿车销量榜我整理好了。\n冠军吉利银河星愿卖了4.4万台，闭眼入基本不踩坑。\n第2、第3名分别是比亚迪海豚（1.7万台）和五菱缤果Pro（1.4万台），预算卡得紧的建议重点看前5。\n预算内优先看名次靠前、箭头向上的，闭眼跟大部队走最稳。你在这个价位看中哪台？评论区聊聊。\n#纯电轿车 #5到10万 #新能源 #购车指南 #汽车榜单 #吉利银河 #比亚迪 #五菱 #星愿"},
    {"file": "W44_D02_零跑榜_9s配音.mov",            "date": "2026-10-27", "time": "08:00", "title": "零跑9月销量榜",
     "desc": "零跑9月战报来了，全系上榜车型共5款。\n扛把子的三款是：零跑A10（2.2万台）、零跑B10（1万台）、零跑C10（1万台）。\n想买零跑的朋友，优先看销量高的这几款，市场验证过的更稳。\n预算内优先看名次靠前、箭头向上的，闭眼跟大部队走最稳。你是零跑车主吗？评论区报个到。\n#零跑 #销量战报 #9月销量 #汽车榜单 #零跑A10"},
    {"file": "W44_D02_燃油轿车10-15万榜_9s配音.mov", "date": "2026-10-27", "time": "18:00", "title": "10到15万燃油轿车销量榜",
     "desc": "预算10-15万的朋友们看过来，9月这个价位的燃油轿车销量榜我整理好了。\n冠军丰田凯美瑞卖了1.3万台，闭眼入基本不踩坑。\n第2、第3名分别是大众迈腾（1.1万台）和大众帕萨特（1万台），预算卡得紧的建议重点看前5。\n燃油车尽量选销量高的，保值率和维修网点都更有保障。你在这个价位看中哪台？评论区聊聊。\n#燃油轿车 #10到15万 #家用车 #购车指南 #汽车榜单 #丰田 #大众 #凯美瑞"},
    {"file": "W44_D03_30万以上SUV榜_9s配音.mov",     "date": "2026-10-28", "time": "08:00", "title": "30万以上SUV销量榜",
     "desc": "预算30万以上的朋友们看过来，9月这个价位的SUV销量榜我整理好了。\n冠军蔚来ES8卖了1.1万台，问界M9紧随其后卖了1万台，闭眼入基本不踩坑。\n第3、第4名分别是蔚来ES9（7,706台）和宝马X5（6,131台），豪华SUV想买稳的看前5。\n预算内优先看名次靠前、箭头向上的，闭眼跟大部队走最稳。你在这个价位看中哪台？评论区聊聊。\n#SUV #30万以上 #新能源 #购车指南 #汽车榜单 #蔚来 #问界 #宝马"},
    {"file": "W44_D03_纯电轿车15-20万榜_9s配音.mov", "date": "2026-10-28", "time": "18:00", "title": "15到20万纯电轿车销量榜",
     "desc": "预算15-20万的朋友们看过来，9月这个价位的纯电轿车销量榜我整理好了。\n冠军比亚迪海豹08EV卖了6,926台，闭眼入基本不踩坑。\n第2、第3名分别是领克10（2,756台）和丰田铂智7（2,000台），预算卡得紧的建议重点看前5。\n预算内优先看名次靠前、箭头向上的，闭眼跟大部队走最稳。你在这个价位看中哪台？评论区聊聊。\n#纯电轿车 #15到20万 #新能源 #购车指南 #汽车榜单 #比亚迪 #领克 #丰田"},
    {"file": "W44_D04_丰田榜_9s配音.mov",            "date": "2026-10-29", "time": "08:00", "title": "丰田9月销量榜",
     "desc": "丰田9月战报来了，全系上榜车型共8款。\n扛把子的三款是：卡罗拉锐放（1.7万台）、RAV4荣放（1.7万台）、凯美瑞（1.3万台）。\n想买丰田的朋友，优先看销量高的这几款，市场验证过的更稳。\n预算内优先看名次靠前、箭头向上的，闭眼跟大部队走最稳。你是丰田车主吗？评论区报个到。\n#丰田 #销量战报 #9月销量 #合资车 #汽车榜单 #卡罗拉锐放"},
    {"file": "W44_D04_近半年销量总榜_9s配音.mov",    "date": "2026-10-29", "time": "18:00", "title": "近半年销量总榜",
     "desc": "近半年销量总榜来了，冠军吉利银河星愿卖出22.3万台，断层领先。\n第2、第3名分别是特斯拉Model Y（19.5万台）和零跑A10（14万台），头部格局很稳。\n拉长周期看，大部队的方向更值得参考。你更信单月还是长期数据？评论区说说。\n#近半年 #销量总榜 #汽车榜单 #吉利银河 #特斯拉 #零跑 #星愿"},
    {"file": "W44_D05_纯电轿车20-30万榜_9s配音.mov", "date": "2026-10-30", "time": "08:00", "title": "20到30万纯电轿车销量榜",
     "desc": "预算20-30万的朋友们看过来，9月这个价位的纯电轿车销量榜我整理好了。\n冠军小米SU7卖了1.6万台，闭眼入基本不踩坑。\n第2、第3名分别是特斯拉Model 3（1.4万台）和极氪007GT（4,934台），预算卡得紧的建议重点看前5。\n预算内优先看名次靠前、箭头向上的，闭眼跟大部队走最稳。你在这个价位看中哪台？评论区聊聊。\n#纯电轿车 #20到30万 #新能源 #购车指南 #汽车榜单 #小米 #特斯拉 #极氪"},
    {"file": "W44_D05_燃油SUV20-30万榜_9s配音.mov",  "date": "2026-10-30", "time": "18:00", "title": "20到30万燃油SUV销量榜",
     "desc": "预算20-30万的朋友们看过来，9月这个价位的燃油SUV销量榜我整理好了。\n冠军奔驰GLC卖了7,920台，闭眼入基本不踩坑。\n第2、第3名分别是奥迪Q5L（6,172台）和宝马X3（4,959台），豪华燃油SUV想买稳的看前5。\n预算内优先看名次靠前、箭头向上的，闭眼跟大部队走最稳。你在这个价位看中哪台？评论区聊聊。\n#燃油SUV #20到30万 #豪华车 #购车指南 #汽车榜单 #奔驰 #奥迪 #宝马"},
    {"file": "W44_D06_插混轿车15-20万榜_9s配音.mov", "date": "2026-10-31", "time": "08:00", "title": "15到20万插混轿车销量榜",
     "desc": "预算15-20万的朋友们看过来，9月这个价位的插混轿车销量榜我整理好了。\n冠军领克10 EM-P卖了1,472台，闭眼入基本不踩坑。\n第2、第3名分别是比亚迪海豹08DM（863台）和大众迈腾PHEV（225台），预算卡得紧的建议重点看前5。\n预算内优先看名次靠前、箭头向上的，闭眼跟大部队走最稳。你在这个价位看中哪台？评论区聊聊。\n#插混轿车 #15到20万 #新能源 #购车指南 #汽车榜单 #领克 #比亚迪 #大众"},
    {"file": "W44_D06_纯电轿车5万以下榜_9s配音.mov", "date": "2026-10-31", "time": "18:00", "title": "5万以下纯电轿车销量榜",
     "desc": "预算5万以内的朋友们看过来，9月这个价位的纯电轿车销量榜我整理好了。\n冠军五菱宏光MINIEV卖了1.4万台，奔腾小马卖了1.2万台，代步首选闭眼入。\n第3名长安Lumin卖了9,704台，预算卡得紧的建议重点看前5。\n预算内优先看名次靠前、箭头向上的，闭眼跟大部队走最稳。你在这个价位看中哪台？评论区聊聊。\n#纯电轿车 #5万以下 #新能源 #购车指南 #汽车榜单 #五菱 #奔腾 #长安"},
    {"file": "W44_D07_燃油轿车20-30万榜_9s配音.mov", "date": "2026-11-01", "time": "08:00", "title": "20到30万燃油轿车销量榜",
     "desc": "预算20-30万的朋友们看过来，9月这个价位的燃油轿车销量榜我整理好了。\n冠军宝马3系卖了9,975台，闭眼入基本不踩坑。\n第2、第3名分别是奔驰E级（8,200台）和奥迪A6L（8,022台），豪华轿车想买稳的看前5。\n预算内优先看名次靠前、箭头向上的，闭眼跟大部队走最稳。你在这个价位看中哪台？评论区聊聊。\n#燃油轿车 #20到30万 #豪华车 #购车指南 #汽车榜单 #宝马 #奔驰 #奥迪"},
    {"file": "W44_D07_吉利榜_9s配音.mov",            "date": "2026-11-01", "time": "18:00", "title": "吉利9月销量榜",
     "desc": "吉利9月战报来了，全系上榜车型共6款。\n扛把子的三款是：星愿（4.4万台）、星越L（1.3万台）、博越L（1.2万台）。\n想买吉利的朋友，优先看销量高的这几款，市场验证过的更稳。\n预算内优先看名次靠前、箭头向上的，闭眼跟大部队走最稳。你是吉利车主吗？评论区报个到。\n#吉利 #销量战报 #9月销量 #国产车 #汽车榜单 #星愿"},
    {"file": "W44_D08_奥迪榜_9s配音.mov",            "date": "2026-11-02", "time": "08:00", "title": "奥迪9月销量榜",
     "desc": "奥迪9月战报来了，全系上榜车型共5款。\n扛把子的三款是：奥迪A6L（8,022台）、奥迪Q5L（6,172台）、奥迪A3（5,376台）。\n想买奥迪的朋友，优先看销量高的这几款，市场验证过的更稳。\n预算内优先看名次靠前、箭头向上的，闭眼跟大部队走最稳。你是奥迪车主吗？评论区报个到。\n#奥迪 #销量战报 #9月销量 #豪华车 #汽车榜单 #奥迪A6L"},
    {"file": "W44_D08_燃油SUV10-15万榜_9s配音.mov", "date": "2026-11-02", "time": "18:00", "title": "10到15万燃油SUV销量榜",
     "desc": "预算10-15万的朋友们看过来，9月这个价位的燃油SUV销量榜我整理好了。\n冠军丰田RAV4荣放卖了1.7万台，闭眼入基本不踩坑。\n第2、第3名分别是吉利星越L（1.3万台）和大众途观L（1.3万台），预算卡得紧的建议重点看前5。\n燃油车尽量选销量高的，保值率和维修网点都更有保障。你在这个价位看中哪台？评论区聊聊。\n#燃油SUV #10到15万 #家用车 #购车指南 #汽车榜单 #丰田 #吉利 #大众"},
]

QUEUE_W45 = [
    {"file": "2026-11-03_0800_纯电轿车累计榜_9s配音.mov",            "date": "2026-11-03", "time": "08:00", "title": "2026年1到9月纯电轿车累计榜",
     "desc": "2026年1到9月，纯电轿车累计销量榜来了，冠军吉利银河星愿卖了44.3万台，断层领跑。\n第2、第3名分别是小米SU7（18.1万台）和比亚迪海豚（16.7万台），想买纯电轿车建议重点看前5。\n预算内优先看名次靠前、箭头向上的，闭眼跟大部队走最稳。你的车排第几？评论区聊聊。\n#纯电轿车 #累计榜 #新能源 #购车指南 #汽车榜单 #吉利银河 #小米 #比亚迪 #星愿"},
    {"file": "2026-11-03_1800_燃油SUV累计榜_9s配音.mov",            "date": "2026-11-03", "time": "18:00", "title": "2026年1到9月燃油SUV榜",
     "desc": "2026年1到9月，燃油SUV累计销量榜来了，冠军吉利博越L卖了18.5万台。\n第2、第3名分别是丰田卡罗拉锐放（16.4万台）和丰田RAV4荣放（16.3万台），想买家用SUV建议重点看前5。\n燃油车尽量选销量高的，保值率和维修网点都更有保障。你在这个领域看中哪台？评论区聊聊。\n#燃油SUV #累计榜 #家用车 #购车指南 #汽车榜单 #吉利 #丰田 #博越L"},
    {"file": "2026-11-04_0800_纯电轿车12万档累计榜_9s配音.mov",     "date": "2026-11-04", "time": "08:00", "title": "2026年1到9月纯电轿车12万",
     "desc": "2026年1到9月，12万左右的纯电轿车累计榜来了，冠军小鹏MONA M03卖了10.3万台。\n第2、第3名分别是firefly萤火虫（6.9万台）和MG 07 EV（5.3万台），预算有限的建议重点看前5。\n预算内优先看名次靠前、箭头向上的，闭眼跟大部队走最稳。你在这个价位看中哪台？评论区聊聊。\n#纯电轿车 #12万档 #新能源 #购车指南 #汽车榜单 #小鹏 #firefly #MG"},
    {"file": "2026-11-04_1800_插混轿车累计榜_9s配音.mov",           "date": "2026-11-04", "time": "18:00", "title": "2026年1到9月插混轿车累计榜",
     "desc": "2026年1到9月，插混轿车累计销量榜来了，冠军比亚迪秦PLUS DM卖了9.7万台。\n第2、第3名分别是比亚迪海豹06DM（8.2万台）和海豹05DM（6.3万台），插混省油之选建议重点看前5。\n预算内优先看名次靠前、箭头向上的，闭眼跟大部队走最稳。你在这个领域看中哪台？评论区聊聊。\n#插混轿车 #累计榜 #新能源 #购车指南 #汽车榜单 #比亚迪 #秦PLUS"},
    {"file": "2026-11-05_0800_燃油轿车累计榜_9s配音.mov",           "date": "2026-11-05", "time": "08:00", "title": "2026年1到9月燃油轿车累计榜",
     "desc": "2026年1到9月，燃油轿车累计销量榜来了，冠军大众朗逸卖了18.5万台。\n第2、第3名分别是丰田凯美瑞（16.1万台）和大众速腾（14.9万台），家用轿车建议重点看前5。\n燃油车尽量选销量高的，保值率和维修网点都更有保障。你在这个领域看中哪台？评论区聊聊。\n#燃油轿车 #累计榜 #家用车 #购车指南 #汽车榜单 #大众 #丰田 #朗逸"},
    {"file": "2026-11-05_1800_纯电SUV20-30万档累计榜_9s配音.mov",   "date": "2026-11-05", "time": "18:00", "title": "2026年1到9月纯电SUV榜",
     "desc": "2026年1到9月，20到30万的纯电SUV累计榜来了，冠军特斯拉Model Y卖了42.8万台，断层领跑。\n第2、第3名分别是理想i6（18.2万台）和小米YU7（17.6万台），这个价位电车建议重点看前5。\n预算内优先看名次靠前、箭头向上的，闭眼跟大部队走最稳。你在这个价位看中哪台？评论区聊聊。\n#纯电SUV #20到30万 #累计榜 #新能源 #购车指南 #汽车榜单 #特斯拉 #理想 #小米"},
    {"file": "2026-11-06_0800_插混SUV累计榜_9s配音.mov",            "date": "2026-11-06", "time": "08:00", "title": "2026年1到9月插混SUV榜",
     "desc": "2026年1到9月，插混SUV累计销量榜来了，冠军方程豹钛7 PHEV卖了16.5万台。\n第2、第3名分别是比亚迪宋Pro DM（15.8万台）和极氪ZEEKR 9X（7.3万台），这个赛道竞争激烈，建议重点看前5。\n预算内优先看名次靠前、箭头向上的，闭眼跟大部队走最稳。你在这个领域看中哪台？评论区聊聊。\n#插混SUV #累计榜 #新能源 #购车指南 #汽车榜单 #方程豹 #比亚迪 #极氪"},
    {"file": "2026-11-06_1800_增程SUV累计榜_9s配音.mov",            "date": "2026-11-06", "time": "18:00", "title": "2026年1到9月增程SUV榜",
     "desc": "2026年1到9月，增程SUV累计销量榜来了，冠军理想L6卖了8.5万台。\n第2、第3名分别是北京越野BJ40增程（3.9万台）和理想L8（3.8万台），增程路线看长期数据更放心。\n预算内优先看名次靠前、箭头向上的，闭眼跟大部队走最稳。你在这个领域看中哪台？评论区聊聊。\n#增程SUV #累计榜 #新能源 #汽车榜单 #理想 #北京越野"},
    {"file": "2026-11-07_0800_五菱累计战报_9s配音.mov",             "date": "2026-11-07", "time": "08:00", "title": "五菱2026年1到9月累计战报",
     "desc": "五菱2026年1到9月累计战报来了，全系上榜车型共10款。\n扛把子的三款是：五菱宏光MINIEV（14.9万台）、缤果Pro（11.1万台）、缤果S（7.4万台）。\n想买五菱的朋友，优先看销量高的这几款，市场验证过的更稳。\n预算内优先看名次靠前、箭头向上的，闭眼跟大部队走最稳。你是五菱车主吗？评论区报个到。\n#五菱 #累计战报 #新能源 #汽车榜单 #宏光MINIEV #缤果"},
    {"file": "2026-11-07_1800_纯电轿车10万档累计榜_9s配音.mov",     "date": "2026-11-07", "time": "18:00", "title": "2026年1到9月纯电轿车10万",
     "desc": "2026年1到9月，10万左右的纯电轿车累计榜来了，冠军比亚迪海豚卖了16.7万台。\n第2、第3名分别是零跑B01（6.2万台）和极狐贝塔S3（5.6万台），预算十万左右建议重点看前5。\n预算内优先看名次靠前、箭头向上的，闭眼跟大部队走最稳。你在这个价位看中哪台？评论区聊聊。\n#纯电轿车 #10万档 #新能源 #购车指南 #汽车榜单 #比亚迪 #零跑 #极狐"},
    {"file": "2026-11-08_0800_宝马累计战报_9s配音.mov",             "date": "2026-11-08", "time": "08:00", "title": "宝马2026年1到9月累计战报",
     "desc": "宝马2026年1到9月累计战报来了，全系上榜车型共9款。\n扛把子的三款是：宝马3系（12.5万台）、宝马5系（8.8万台）、宝马X3（7.3万台）。\n想买宝马的朋友，优先看销量高的这几款，市场验证过的更稳。\n预算内优先看名次靠前、箭头向上的，闭眼跟大部队走最稳。你是宝马车主吗？评论区报个到。\n#宝马 #累计战报 #豪华车 #汽车榜单 #宝马3系"},
    {"file": "2026-11-08_1800_本田累计战报_9s配音.mov",             "date": "2026-11-08", "time": "18:00", "title": "本田2026年1到9月累计战报",
     "desc": "本田2026年1到9月累计战报来了，全系上榜车型共10款。\n扛把子的三款是：本田CR-V（12.0万台）、雅阁（7.6万台）、皓影（5.7万台）。\n想买本田的朋友，优先看销量高的这几款，市场验证过的更稳。\n预算内优先看名次靠前、箭头向上的，闭眼跟大部队走最稳。你是本田车主吗？评论区报个到。\n#本田 #累计战报 #合资车 #汽车榜单 #CR-V"},
    {"file": "2026-11-09_0800_MPV累计榜_9s配音.mov",                "date": "2026-11-09", "time": "08:00", "title": "2026年1到9月MPV累计榜",
     "desc": "2026年1到9月，MPV累计销量榜来了，冠军丰田赛那卖了7.9万台。\n第2、第3名分别是魏牌高山PHEV（5.9万台）和腾势D9 DM（4.8万台），家用商用MPV建议重点看前5。\n预算内优先看名次靠前、箭头向上的，闭眼跟大部队走最稳。你在这个领域看中哪台？评论区聊聊。\n#MPV #累计榜 #家用车 #汽车榜单 #丰田 #魏牌 #腾势"},
    {"file": "2026-11-09_1800_10万以下轿车累计榜_9s配音.mov",       "date": "2026-11-09", "time": "18:00", "title": "2026年1到9月10万以内轿车",
     "desc": "2026年1到9月，10万以内的轿车累计销量榜来了，冠军吉利银河星愿卖了44.3万台，断层领跑。\n第2、第3名分别是大众朗逸（18.5万台）和比亚迪海豚（16.7万台），预算紧张的朋友建议重点看前5。\n预算内优先看名次靠前、箭头向上的，闭眼跟大部队走最稳。你在这个价位看中哪台？评论区聊聊。\n#轿车 #10万以内 #累计榜 #家用车 #购车指南 #汽车榜单 #吉利银河 #大众 #比亚迪 #星愿"},
]

VIDEO_DIR = "/Users/peace/Desktop/money/AI评车/流水线/周交付物"
ALBUM = "9月汽车销售榜单"  # 保留常量；2026-10-31 起铁律「不加合集」，publish_one 不再调用 select_album


def _ensure_no_dialog():
    """若页面有原生 dialog（beforeunload 等）则拒绝（留在当前页）。"""
    try:
        info = bu.page_info()
        if info and info.get('dialog', {}).get('is_open'):
            bu.handle_dialog(accept=False)
            time.sleep(1)
            return 'closed'
        return 'none'
    except Exception:
        return 'none'


def _js_retry(expr, retries=2):
    """执行 JS，若被原生 dialog 拦截则关闭后重试。"""
    for _ in range(retries + 1):
        try:
            return bu.js("(() => { const w = document.querySelector('wujie-app'); const doc = (w && w.shadowRoot) ? w.shadowRoot : document; try { " + expr + " } catch(e) { return 'ERR:' + e.message; } })()")
        except Exception as e:
            if 'native dialog' in str(e) or 'dialog is open' in str(e):
                _ensure_no_dialog()
                time.sleep(1)
                continue
            raise
    return 'ERR:dialog-loop'


def _js(doc_expr):
    """执行一段 JS 表达式（自动注入 wujie doc），返回文本。"""
    return _js_retry(doc_expr)


def _safe_click_xy(x, y, retries=2):
    """真实坐标点击，若被原生 dialog 拦截则关闭后重试。"""
    for _ in range(retries + 1):
        try:
            bu.click_xy(x, y)
            return 'ok'
        except Exception as e:
            if 'native dialog' in str(e) or 'dialog is open' in str(e):
                _ensure_no_dialog()
                time.sleep(1)
                continue
            raise
    return 'ERR:dialog-loop'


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
    发布页点「声明原创」开关 → 弹窗勾选协议复选框 → 确认。
    wujie shadow DOM 中 JS 派发事件对 Vue/antd 无效，必须真实坐标点击；
    弹窗元素用 elementFromPoint 动态校准（窗口尺寸自适应，不再用固定坐标）。"""
    # 1 发布页找「声明原创」可点元素（开关行）
    r = _js("const els = Array.from(doc.querySelectorAll('div,span,label,button,[class*=original],[class*=copyright]')).filter(x => (x.textContent||'').trim().indexOf('声明原创') >= 0 && (x.textContent||'').trim().length <= 12 && x.className && typeof x.className === 'string' && x.className.indexOf('declare-original-checkbox') < 0); if (!els.length) return 'no-switch'; const el = els[els.length-1]; el.scrollIntoView({block:'center'}); ['pointerdown','mousedown','mouseup','click'].forEach(ev => el.dispatchEvent(new MouseEvent(ev,{bubbles:true,cancelable:true,view:window}))); return 'clicked';")
    if r != 'clicked':
        return r
    time.sleep(1.5)
    # 2 弹窗内勾选协议：定位协议文字行/checkbox（真实坐标点击）
    rc = _cal_coords("(() => { const dl = doc.querySelector('.intercept-original-dialog, [class*=original][class*=dialog], [class*=dialog][class*=original]'); if (!dl) return null; const cb = dl.querySelector('input[type=checkbox]'); if (cb) return cb; const t = Array.from(dl.querySelectorAll('label,div,span')).find(x => (x.textContent||'').indexOf('同意') >= 0 || (x.textContent||'').indexOf('协议') >= 0); return t || null; })()")
    if isinstance(rc, dict):
        _safe_click_xy(rc['x'], rc['y'])
    else:
        print('original-checkbox:', rc)
    time.sleep(1)
    # 3 弹窗确认按钮（文本「声明原创」/「确认」，真实坐标点击）
    rb = _cal_coords("(() => { const dl = doc.querySelector('.intercept-original-dialog, [class*=original][class*=dialog], [class*=dialog][class*=original]'); if (!dl) return null; return Array.from(dl.querySelectorAll('button')).find(x => (x.textContent||'').trim() === '声明原创' || (x.textContent||'').trim() === '确认'); })()")
    if isinstance(rb, dict):
        _safe_click_xy(rb['x'], rb['y'])
    else:
        print('original-confirm:', rb)
    time.sleep(1.5)
    # 4 验证弹窗是否关闭
    rv = _js("const dls = Array.from(doc.querySelectorAll('[class*=dialog]')).filter(x => x.offsetParent && x.getBoundingClientRect().height > 0 && (x.innerText||'').indexOf('原创') >= 0); return dls.length ? 'still-open' : 'closed';")
    return rv


def _coords_js(expr):
    """执行 expr 定位目标元素并返回可点击坐标（先滚动到视口中心，clamp 到 [30,970]）。
    expr 是一段返回元素或 null 的 JS 表达式，运行在 wujie shadow root 上下文中。"""
    js = ("const el = " + expr + "; if (!el) return 'no-el'; "
          "el.scrollIntoView({block:'center', inline:'center'}); "
          "const rc = el.getBoundingClientRect(); if (rc.width < 5) return 'hidden'; "
          "let x = rc.x + rc.width/2, y = rc.y + rc.height/2; "
          "x = Math.min(Math.max(x, 30), Math.max(window.innerWidth - 30, 30)); "
          "y = Math.min(Math.max(y, 30), Math.max(window.innerHeight - 30, 30)); "
          "return JSON.stringify({x: Math.round(x/window.innerWidth*1000), y: Math.round(y/window.innerHeight*1000)});")
    return _js(js)


def _cal_coords(expr, expect_txt=None, retries=4):
    """比 _coords_js 更可靠的定位：取元素 rect 中心像素坐标，用 elementFromPoint 校验
    （shadow DOM 中 rect 可能带偏移；elementFromPoint 命中的才是真实视口位置）。
    返回 {'x':千分比, 'y':千分比, 'px':像素x, 'py':像素y, 'hit':命中文本} 或 'hidden:..'。
    """
    for i in range(retries):
        js = ("const el = " + expr + "; if (!el) return 'no-el'; "
              "el.scrollIntoView({block:'center', inline:'center'}); "
              "const rc = el.getBoundingClientRect(); if (rc.width < 5) return 'hidden'; "
              "const cx = rc.x + rc.width/2, cy = rc.y + rc.height/2; "
              "const hit = (document.elementFromPoint ? document.elementFromPoint(cx, cy) : null); "
              "const ht = hit ? (hit.textContent||'').trim() : ''; "
              "return JSON.stringify({px: Math.round(cx), py: Math.round(cy), hit: ht.slice(0,8), "
              "rx: Math.round(rc.x), ry: Math.round(rc.y), rw: Math.round(rc.width), rh: Math.round(rc.height), "
              "vw: window.innerWidth, vh: window.innerHeight});")
        rr = _js(js)
        if rr is None:
            time.sleep(1)
            continue
        if not rr.startswith('{'):
            return 'no-el:' + str(rr)[:40]
        try:
            d = json.loads(rr)
        except Exception:
            time.sleep(1)
            continue
        if d.get('rw', 0) < 5:
            time.sleep(1)
            continue
        if expect_txt and d.get('hit') != expect_txt and d.get('hit', '') != expect_txt:
            # 命中的不是目标元素：以 elementFromPoint 命中的为准，尝试微调后重试
            time.sleep(1)
            continue
        x = int(d['px'] / d['vw'] * 1000)
        y = int(d['py'] / d['vh'] * 1000)
        return {'x': min(max(x, 10), 990), 'y': min(max(y, 10), 990), 'px': d['px'], 'py': d['py'], 'hit': d.get('hit', '')}
    return 'hidden:cal-retries'


def set_schedule(date_str, time_str):
    """date_str: 2026-10-19, time_str: 18:00。
    发布页 Vue 组件只响应真实鼠标事件：
      - 打开日历面板 = 真实坐标点击「发表时间」输入框（切定时后该输入框才出现）
      - 翻月/选日 = td/箭头 elementFromPoint 校准坐标后 bu.click_xy 真实点击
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
    expr_input = "Array.from(doc.querySelectorAll('input.weui-desktop-form__input')).find(i => (i.value||'').indexOf('20') >= 0)"
    r_open = _cal_coords(expr_input)
    if isinstance(r_open, dict):
        _safe_click_xy(r_open['x'], r_open['y'])
        time.sleep(1.5)
    else:
        return 'open-fail:' + str(r_open)

    # 3 翻月：label 形如 "2026年10月"，目标月份不在则点右箭头翻月
    def _label():
        return _js("const pk = doc.querySelector('.weui-desktop-picker__date'); if (!pk) return 'no-picker'; const ls = pk.querySelectorAll('.weui-desktop-picker__panel__label'); let label = pk.querySelector('.weui-desktop-picker__panel__label'); if (label && label.textContent.trim().indexOf('月') < 0) label = ls[ls.length-1]; if (!label) return 'no-label'; return (label.textContent||'').trim();")
    label_txt = _label()
    if label_txt in ('no-picker', 'no-label', 'hidden'):
        return 'month-fail:' + label_txt
    month_key = str(int(month_part)) + '月'
    for _ in range(2):
        if month_key in label_txt.replace(' ', ''):
            break
        r_turn = _cal_coords("(() => { const pk = doc.querySelector('.weui-desktop-picker__date'); if (!pk) return null; return pk.querySelector('.weui-desktop-btn__icon__right'); })()")
        if isinstance(r_turn, dict):
            _safe_click_xy(r_turn['x'], r_turn['y'])
            time.sleep(1.2)
            label_txt = _label()
        else:
            return 'turn-fail:' + str(r_turn)

    # 4 选日：elementFromPoint 校准 td（取最后一个匹配，避免点到上月/下月灰显格）
    expr_day = "(() => { const pk2 = doc.querySelector('.weui-desktop-picker__date'); if (!pk2) return null; const tds = Array.from(pk2.querySelectorAll('td')).filter(c => (c.textContent||'').trim() === %r); if (!tds.length) return null; return tds[tds.length-1]; })()" % day_part
    r2 = _cal_coords(expr_day, expect_txt=day_part)
    if isinstance(r2, dict):
        _safe_click_xy(r2['x'], r2['y'])
    else:
        return 'day-fail:' + str(r2)
    time.sleep(1.2)

    # 5 点击时间文本展开时分面板（elementFromPoint 校准）
    expr_t = "(() => { const dd = doc.querySelector('.weui-desktop-picker__dd'); if (!dd) return null; return dd.querySelector('.weui-desktop-picker__time'); })()"
    r_t = _cal_coords(expr_t)
    if isinstance(r_t, dict):
        _safe_click_xy(r_t['x'], r_t['y'])
        time.sleep(1.2)
    else:
        return 'time-open-fail:' + str(r_t)

    # 6 选时分：JS dispatch li（实证有效）
    r3 = _js("const ddt = doc.querySelector('.weui-desktop-picker__dd__time'); if (!ddt) return 'no-time-dd'; const ps = ddt.querySelectorAll('.weui-desktop-picker__time__panel'); if (!ps.length) return 'no-panels'; const hl = Array.from(ps[0].querySelectorAll('li')).find(x => (x.textContent||'').trim() === %r); if (!hl) return 'no-hour'; const ml = Array.from(ps[1].querySelectorAll('li')).find(x => (x.textContent||'').trim() === %r); if (!ml) return 'no-min'; ['mousedown','mouseup','click'].forEach(ev => hl.dispatchEvent(new MouseEvent(ev,{bubbles:true,cancelable:true,view:window}))); ['mousedown','mouseup','click'].forEach(ev => ml.dispatchEvent(new MouseEvent(ev,{bubbles:true,cancelable:true,view:window}))); return 'ok';" % (hour_part, min_part))
    if r3 != 'ok':
        return 'time-fail:' + r3
    time.sleep(1)

    # 7 关闭面板
    _safe_click_xy(150, 200)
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
                _safe_click_xy(cx, cy)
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
    if rel.startswith(('W45_', '2026-W45', '2026-11-')):
        wk = 'W45'
    elif rel.startswith(('W44_', '2026-W44')):
        wk = 'W44'
    else:
        wk = 'W43'
    vid_dir = (VIDEO_DIR + "/2026-W45_汇总/3_视频/直接发布版" if wk == 'W45'
               else VIDEO_DIR + "/2026-W43_汇总/3_视频/直接发布版" if wk == 'W43'
               else VIDEO_DIR + "/2026-W44_汇总/3_视频/直接发布版")
    path = vid_dir + "/" + rel
    result = {"file": rel, "status": "start"}
    try:
        # 0 进入发布页（若当前已是 create 页则直接复用，避免 beforeunload）
        try:
            cur = bu.page_info().get('url', '')
        except Exception:
            cur = ''
        if '/post/create' not in cur:
            _ensure_no_dialog()
            bu.navigate("https://channels.weixin.qq.com/platform/post/create")
            bu.wait_for_load(timeout=15)
            time.sleep(3)
        close_unsaved_dialog()
        _ensure_no_dialog()
        time.sleep(1)
        # 1 上传
        up = upload_video(path)
        print('STEP upload:', up)
        if up != 'uploaded':
            result['status'] = 'upload-fail:' + up
            return result
        # 2 标题
        t = fill_title(title)
        print('STEP title:', t)
        time.sleep(0.5)
        # 3 描述
        d = fill_desc(desc)
        print('STEP desc:', d)
        time.sleep(0.5)
        # 4 合集（2026-10-31 铁律：不加合集，跳过 select_album）
        a = 'skipped-no-album'
        # 5 标注
        m = select_ai_mark()
        print('STEP mark:', m)
        time.sleep(0.8)
        # 5.5 声明原创（铁律必勾）
        o = select_original()
        print('STEP original:', o)
        time.sleep(0.8)
        # 6 定时
        sched = set_schedule(date_str, time_str)
        print('STEP schedule:', sched)
        expect = date_str + ' ' + time_str
        # 保护：定时值必须等于期望值，否则中止发表（防止默认时间被错误提交）
        if sched != expect:
            result.update({"status": 'schedule-mismatch', "schedule": sched, "title": t, "desc": d, "album": a, "mark": m, "original": o})
            return result
        # 7 发表
        url = publish_and_confirm()
        print('STEP publish:', url)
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
