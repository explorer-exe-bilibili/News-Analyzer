/* 观澜 GUANLAN · 演示数据
 * 所有内容均为教学演示用虚构数据，不对应真实事件、机构或个人。
 */
(function () {
  "use strict";

  const DAY = 86400000;
  const now = new Date();
  const pad = (n) => String(n).padStart(2, "0");
  const monthDay = (d) => `${d.getMonth() + 1}月${d.getDate()}日`;
  const shortDate = (d) => `${pad(d.getMonth() + 1)}/${pad(d.getDate())}`;
  const dateOffset = (n) => new Date(now.getTime() + n * DAY);

  const events = [
    {
      id: "phone-class",
      title: "多所高校试点“无手机课堂”，必要之举还是形式主义？",
      category: "教育",
      risk: "中",
      riskLevel: "medium",
      heat: 1286000,
      heatDelta: 42.8,
      sentiment: { positive: 22, neutral: 45, negative: 33 },
      stance: { support: 34, neutral: 28, question: 38 },
      sources: ["微博", "知乎", "抖音", "新闻"],
      time: "2 小时前",
      firstSeen: "昨天 21:10",
      summary:
        "本周起，江州大学等 3 所高校在部分课堂试行“手机入袋”，引发师生与网友热议。支持者认为有助于提升课堂专注度，反对者则质疑执行方式与成人自主权。",
      keywords: ["无手机课堂", "形式主义", "成人自主权", "课堂秩序", "大学治理"],
      ai: {
        headline: "情绪回落，但立场分歧仍在。",
        summary:
          "议题已由“课堂管理”扩散至“大学自治与成人教育边界”。情绪强度较高，但诉求相对集中，属于可控的价值观争论。负面表达主要指向“一刀切”与“形式主义”，并非否定教学质量改革本身。",
        insights: [
          "负面峰值与一段“教师强制收手机”的短视频高度相关，传播集中在 18—24 岁用户。",
          "“形式主义”“成年人的自觉”成为质疑方的核心叙事框架，支持方则强调课堂公平。",
          "校方尚未统一回应，信息真空正在放大对执行细节的猜测。",
        ],
        suggestions: [
          "24 小时内发布执行细则说明，明确适用范围、例外情形与申诉渠道。",
          "用师生共创的课堂案例替代强硬回应，降低“被管理”的对立感。",
          "设置一周观察期，公开匿名问卷结果，把争议转化为共同改进。",
        ],
        confidence: 91,
        responseWindow: "24 小时",
      },
      metrics: { speed: "3.2×", platforms: 4, kols: 18, mood: "-0.21" },
      timeline: [
        { day: -1, time: "21:10", label: "首发", desc: "学生匿名投稿，称课堂开始统一收手机。" },
        { day: -1, time: "23:40", label: "扩散", desc: "微博话题进入本地热搜，教育博主跟进。" },
        { day: 0, time: "10:30", label: "峰值", desc: "一段教师回应视频流出，声量达到峰值。" },
        { day: 0, time: "14:05", label: "回应", desc: "校方表示“自愿试点、不强制”，舆论出现分化。" },
        { day: 0, time: "16:20", label: "转向", desc: "讨论转向大学治理与学生参与权。" },
      ],
      comments: [
        {
          user: "@青石巷口",
          platform: "微博",
          time: "1 小时前",
          stance: "question",
          text: "不反对课堂管理，但把成年人当高中生管，真的合适吗？如果要收，先把规则讲清楚，别搞突然袭击。",
          tag: "执行方式",
          likes: 1286,
          score: -0.72,
        },
        {
          user: "@半页笔记",
          platform: "知乎",
          time: "2 小时前",
          stance: "support",
          text: "作为老师，我理解这个尝试。问题不在手机，而在课堂有没有值得听的内容。至少它让更多人开始讨论课堂质量。",
          tag: "课堂秩序",
          likes: 864,
          score: 0.61,
        },
        {
          user: "@晚风与旧书",
          platform: "小红书",
          time: "3 小时前",
          stance: "neutral",
          text: "看了几篇报道，每所学校的做法好像不一样。先别急着贴“形式主义”的标签，等细则出来再说。",
          tag: "观望",
          likes: 512,
          score: 0.08,
        },
        {
          user: "@媒介观察员",
          platform: "微博",
          time: "4 小时前",
          stance: "question",
          text: "真正的议题不是手机，而是学生有没有参与规则制定的权利。没有程序的正当性，再好的初衷也会变形。",
          tag: "大学治理",
          likes: 2301,
          score: -0.44,
        },
        {
          user: "@江州小透明",
          platform: "抖音",
          time: "5 小时前",
          stance: "support",
          text: "我们班试点一周，抬头率确实高了。关键是老师要真的讲得好，不然收了手机也是在发呆。",
          tag: "课堂体验",
          likes: 973,
          score: 0.53,
        },
        {
          user: "@一页纸",
          platform: "新闻",
          time: "6 小时前",
          stance: "neutral",
          text: "与其争论该不该收，不如做个对照实验：同一门课、两套规则、一学期数据。让证据说话。",
          tag: "实证建议",
          likes: 648,
          score: 0.12,
        },
      ],
      related: ["micro-major", "digital-elders"],
    },
    {
      id: "citywalk",
      title: "“城市漫步”走红：年轻人重新发现附近",
      category: "文化",
      risk: "低",
      riskLevel: "low",
      heat: 986000,
      heatDelta: 18.4,
      sentiment: { positive: 46, neutral: 38, negative: 16 },
      stance: { support: 52, neutral: 31, question: 17 },
      sources: ["小红书", "微博", "抖音", "B站"],
      time: "4 小时前",
      firstSeen: "昨天 18:30",
      summary:
        "不打卡景点、不赶行程，沿着街道慢慢走。Citywalk 从小众爱好变成青年文化现象，也带火了“附近性”“15 分钟生活圈”等公共议题。",
      keywords: ["城市漫步", "附近性", "青年文化", "公共空间", "松弛感"],
      ai: {
        headline: "一次温和而持久的城市文化热。",
        summary:
          "情绪以治愈、松弛和在地认同为主，负面声量很低。讨论正从“怎么玩”转向“城市为谁而建”，具备转化为公共文化议题的潜力。商业营销开始介入，需警惕内容同质化稀释真实表达。",
        insights: [
          "“附近”“松弛感”“不花钱的快乐”构成核心情感叙事。",
          "小红书与 B 站形成两种内容路径：生活方式分享与城市空间观察。",
          "文旅账号跟进速度快，商业化内容占比一周内上升 9 个百分点。",
        ],
        suggestions: [
          "策划“城市观察”专题，邀请居民讲述自己的日常路线。",
          "与本地公共文化空间联动，避免把漫步变成新的消费打卡。",
          "保留素人叙事，控制商业植入比例。",
        ],
        confidence: 88,
        responseWindow: "72 小时",
      },
      metrics: { speed: "1.6×", platforms: 4, kols: 26, mood: "0.48" },
      timeline: [
        { day: -2, time: "19:20", label: "萌芽", desc: "本地生活博主发布三条漫步路线。" },
        { day: -1, time: "12:10", label: "扩散", desc: "“附近性”话题进入小红书热榜。" },
        { day: 0, time: "09:40", label: "破圈", desc: "主流媒体加入讨论城市公共空间。" },
        { day: 0, time: "15:00", label: "转向", desc: "文旅账号集中跟进，商业化讨论出现。" },
      ],
      related: ["night-school", "short-drama"],
    },
    {
      id: "ai-photo",
      title: "AI 修复老照片走红，隐私边界引发担忧",
      category: "科技",
      risk: "中",
      riskLevel: "medium",
      heat: 842000,
      heatDelta: 26.1,
      sentiment: { positive: 31, neutral: 36, negative: 33 },
      stance: { support: 41, neutral: 27, question: 32 },
      sources: ["微博", "知乎", "B站", "抖音"],
      time: "5 小时前",
      firstSeen: "昨天 22:45",
      summary:
        "上传一张模糊的旧照，几秒钟就能得到清晰版本。AI 修复服务在社交平台迅速走红，但“人脸数据会不会被留存”成为新的争议焦点。",
      keywords: ["AI修复", "人脸数据", "隐私边界", "数字遗产", "技术伦理"],
      ai: {
        headline: "技术惊叹与隐私焦虑并行。",
        summary:
          "正面情绪集中在“重逢”“记忆”等情感叙事，负面情绪则指向数据留存与二次使用的不透明。争议尚处早期，但“上传即授权”的默认条款容易引发长期不信任。",
        insights: [
          "“奶奶的照片”类内容传播力最强，情感浓度显著高于产品测评。",
          "知乎讨论更关注技术原理与合规，抖音评论更关注价格与效果。",
          "“数据会不会被拿去训练”是负面声量中重复率最高的问题。",
        ],
        suggestions: [
          "在产品页明示数据用途、留存时长与删除方式。",
          "提供本地处理或一次性删除选项，降低上传顾虑。",
          "邀请技术伦理研究者参与公开讨论，避免自说自话。",
        ],
        confidence: 86,
        responseWindow: "48 小时",
      },
      metrics: { speed: "2.4×", platforms: 4, kols: 21, mood: "-0.06" },
      timeline: [
        { day: -1, time: "22:45", label: "走红", desc: "一条修复奶奶旧照的视频获百万播放。" },
        { day: 0, time: "08:20", label: "扩散", desc: "多款同类小程序被集中推荐。" },
        { day: 0, time: "12:50", label: "争议", desc: "技术博主提出人脸数据留存疑问。" },
        { day: 0, time: "17:10", label: "回应", desc: "部分产品补充隐私说明，讨论仍在继续。" },
      ],
      related: ["digital-elders", "phone-class"],
    },
    {
      id: "night-school",
      title: "“夜校热”背后：公共文化服务如何接住年轻人",
      category: "文化",
      risk: "低",
      riskLevel: "low",
      heat: 663000,
      heatDelta: 9.6,
      sentiment: { positive: 58, neutral: 33, negative: 9 },
      stance: { support: 61, neutral: 30, question: 9 },
      sources: ["小红书", "新闻", "抖音"],
      time: "7 小时前",
      firstSeen: "昨天 16:05",
      summary:
        "从书法、陶艺到即兴戏剧，夜间公共文化课程一座难求。年轻人用“上夜校”重建线下社交，也让公共文化服务的供给能力经受考验。",
      keywords: ["夜校", "公共文化", "青年社交", "课程供给", "线下生活"],
      ai: {
        headline: "一场需求与供给的双向奔赴。",
        summary:
          "情绪整体积极，“抢课”“治愈”“认识新朋友”是高频表达。少量负面声音集中在课程名额与收费透明度，属于服务体验问题，而非价值冲突。",
        insights: [
          "“比刷手机有意思”成为最易传播的用户表达。",
          "课程供给不足导致“秒空”，黄牛与转课现象开始出现。",
          "成功案例多依托文化馆、书店与社区空间合作。",
        ],
        suggestions: [
          "公开课程排期与候补机制，减少信息不对称。",
          "增加低价体验课，优先覆盖首次参与者。",
          "收集用户需求，形成可持续的课程共创机制。",
        ],
        confidence: 90,
        responseWindow: "72 小时",
      },
      metrics: { speed: "1.2×", platforms: 3, kols: 14, mood: "0.57" },
      timeline: [
        { day: -3, time: "10:00", label: "开课", desc: "新一期夜校开放报名，热门课程秒空。" },
        { day: -1, time: "20:30", label: "扩散", desc: "学员分享笔记登上小红书热榜。" },
        { day: 0, time: "11:15", label: "讨论", desc: "媒体聚焦公共文化服务供给。" },
      ],
      related: ["citywalk", "micro-major"],
    },
    {
      id: "scenic-booking",
      title: "景区预约制调整被指不便，老年游客成焦点",
      category: "社会",
      risk: "高",
      riskLevel: "high",
      heat: 512000,
      heatDelta: 63.2,
      sentiment: { positive: 18, neutral: 35, negative: 47 },
      stance: { support: 22, neutral: 24, question: 54 },
      sources: ["微博", "抖音", "新闻"],
      time: "38 分钟前",
      firstSeen: "今天 14:20",
      summary:
        "某景区将现场售票窗口缩减为两个，主推线上分时预约。多名游客反映老年人操作困难、临时放票规则不清，相关视频在短视频平台快速扩散。",
      keywords: ["预约制", "老年游客", "数字鸿沟", "景区服务", "线下通道"],
      ai: {
        headline: "服务流程问题，正在转化为信任问题。",
        summary:
          "负面情绪升温快，但目前诉求具体、可解决。核心矛盾是“效率优先”的流程设计与“数字包容”的公共服务目标之间的冲突。若回应及时，议题可在 48 小时内回落。",
        insights: [
          "负面峰值由一段老人排队 40 分钟的视频触发，情绪词“折腾”出现频率最高。",
          "“不会用手机就不配旅游吗”成为最具传播力的质问框架。",
          "本地媒体已开始跟进，存在向更大范围公共服务议题扩散的风险。",
        ],
        suggestions: [
          "12 小时内回应，先承认不便，再公布改进时间表。",
          "立即恢复并标识人工窗口，为老年游客提供现场协助。",
          "公开分时预约余票规则，避免“临时放票”造成二次舆情。",
        ],
        confidence: 93,
        responseWindow: "12 小时",
      },
      metrics: { speed: "4.6×", platforms: 3, kols: 9, mood: "-0.58" },
      timeline: [
        { day: 0, time: "14:20", label: "首发", desc: "游客发布老人排队视频，配文“太折腾”。" },
        { day: 0, time: "15:05", label: "升温", desc: "本地资讯号转发，负面声量快速上升。" },
        { day: 0, time: "15:42", label: "预警", desc: "负面增幅触发红色预警阈值。" },
        { day: 0, time: "16:10", label: "跟进", desc: "媒体致电景区，尚未获得正式回应。" },
      ],
      related: ["digital-elders", "citywalk"],
    },
    {
      id: "short-drama",
      title: "短剧出海：文化输出，还是新的刻板印象？",
      category: "文化",
      risk: "中",
      riskLevel: "medium",
      heat: 438000,
      heatDelta: 14.2,
      sentiment: { positive: 27, neutral: 42, negative: 31 },
      stance: { support: 30, neutral: 38, question: 32 },
      sources: ["知乎", "微博", "B站"],
      time: "6 小时前",
      firstSeen: "昨天 23:15",
      summary:
        "国产短剧在海外平台持续升温，一边被视为文化输出的新渠道，一边因“霸总”“逆袭”等套路被批评强化刻板印象。",
      keywords: ["短剧出海", "文化输出", "刻板印象", "叙事套路", "跨文化传播"],
      ai: {
        headline: "一个需要长期观察的文化传播样本。",
        summary:
          "讨论理性度较高，正反双方都承认商业成功，但在“文化价值”上分歧明显。短期不具备爆发式风险，适合做深度内容而非即时回应。",
        insights: [
          "“爽感无国界”是最常见的支持理由，批评集中在人物设定与性别叙事。",
          "海外观众的二创与评论正在反向影响国内讨论。",
          "议题具有长尾属性，适合以研究、访谈等形式持续跟进。",
        ],
        suggestions: [
          "避免用“文化输出”单一框架概括复杂的跨文化接受过程。",
          "收集海外用户真实反馈，补充被忽略的受众视角。",
          "策划专题讨论，把争议转化为文化研究的公共素材。",
        ],
        confidence: 82,
        responseWindow: "长期观察",
      },
      metrics: { speed: "1.4×", platforms: 3, kols: 12, mood: "-0.02" },
      timeline: [
        { day: -1, time: "23:15", label: "起势", desc: "行业账号发布短剧出海数据。" },
        { day: 0, time: "09:30", label: "争论", desc: "“文化输出还是刻板印象”登上知乎热榜。" },
        { day: 0, time: "13:40", label: "延伸", desc: "海外观众二创视频被搬运回国内。" },
      ],
      related: ["citywalk", "ai-photo"],
    },
    {
      id: "digital-elders",
      title: "“数字遗民”：老年人如何跨过智能门槛",
      category: "社会",
      risk: "中",
      riskLevel: "medium",
      heat: 356000,
      heatDelta: 7.8,
      sentiment: { positive: 35, neutral: 41, negative: 24 },
      stance: { support: 44, neutral: 33, question: 23 },
      sources: ["微博", "新闻", "抖音"],
      time: "9 小时前",
      firstSeen: "昨天 14:40",
      summary:
        "挂号、打车、点餐、缴费……越来越多的日常服务迁移到手机端。一组关于老人“不会用、不敢用”的街采视频，再次把数字鸿沟推到公众面前。",
      keywords: ["数字遗民", "适老化", "数字鸿沟", "公共服务", "代际互助"],
      ai: {
        headline: "共情是主调，具体场景才是答案。",
        summary:
          "整体情绪以同情与反思为主，攻击性较低。传播效果最好的内容不是抽象呼吁，而是“教爸妈用手机”的具体方法和适老化改造案例。",
        insights: [
          "“我爸妈也这样”式讲述显著提升转发意愿。",
          "医院挂号、公交扫码、餐厅点单是讨论最集中的三个场景。",
          "适老化改造的正向案例更容易获得跨代际认同。",
        ],
        suggestions: [
          "征集具体办事场景，形成可操作的问题清单。",
          "报道已落地的适老化改造案例，提供可复制经验。",
          "避免把老年人描绘成单一的“受害者”，保留其主体性。",
        ],
        confidence: 87,
        responseWindow: "48 小时",
      },
      metrics: { speed: "1.1×", platforms: 3, kols: 7, mood: "0.11" },
      timeline: [
        { day: -1, time: "14:40", label: "首发", desc: "街采视频《爸妈的手机》发布。" },
        { day: -1, time: "21:10", label: "共情", desc: "“我教了妈妈十遍”话题引发接力。" },
        { day: 0, time: "10:25", label: "延伸", desc: "媒体盘点各地适老化改造案例。" },
      ],
      related: ["scenic-booking", "phone-class"],
    },
    {
      id: "micro-major",
      title: "高校“微专业”改革，文科生要不要学编程？",
      category: "教育",
      risk: "低",
      riskLevel: "low",
      heat: 298000,
      heatDelta: 5.3,
      sentiment: { positive: 39, neutral: 44, negative: 17 },
      stance: { support: 43, neutral: 36, question: 21 },
      sources: ["知乎", "微博", "新闻"],
      time: "11 小时前",
      firstSeen: "昨天 11:00",
      summary:
        "多所高校推出面向文科生的“AI 与数据素养”微专业，课程涵盖 Python、数据分析与智能体应用。支持者视为就业竞争力，质疑者担心变成新的“技能焦虑”。",
      keywords: ["微专业", "文科生", "AI素养", "跨学科", "就业焦虑"],
      ai: {
        headline: "讨论理性，焦虑真实。",
        summary:
          "舆论整体温和，核心不是“要不要学”，而是“怎么学、学了做什么”。把技术能力与人文问题意识结合的具体案例最受欢迎，空泛的“文科无用论”容易引发反感。",
        insights: [
          "“AI 是工具，不是目的”是最高赞评论的共同立场。",
          "学生更关心课程质量与学分认定，而非宏大叙事。",
          "人文社科与 AI 结合的真实项目案例传播效果最好。",
        ],
        suggestions: [
          "展示跨学科项目的真实成果，而非只谈就业率。",
          "明确课程定位：素养教育而非职业技能速成。",
          "邀请学生参与课程设计，降低“被安排”的抵触。",
        ],
        confidence: 85,
        responseWindow: "长期观察",
      },
      metrics: { speed: "1.0×", platforms: 3, kols: 6, mood: "0.19" },
      timeline: [
        { day: -1, time: "11:00", label: "发布", desc: "高校公布微专业招生简章。" },
        { day: -1, time: "19:30", label: "讨论", desc: "“文科生学编程”登上知乎热榜。" },
        { day: 0, time: "09:10", label: "延伸", desc: "学生分享课程体验与作业难度。" },
      ],
      related: ["phone-class", "night-school"],
    },
  ];

  /* ---------- 为次要事件补全代表性观点 ---------- */
  const fallbackComments = {
    citywalk: [
      {
        user: "@沿线散步",
        platform: "小红书",
        time: "2 小时前",
        stance: "support",
        text: "最喜欢的路线没有名字，就是从菜市场走到河边。城市漫步让我第一次认真看见自己住了五年的地方。",
        tag: "在地体验",
        likes: 892,
        score: 0.66,
      },
      {
        user: "@城市切片",
        platform: "B站",
        time: "4 小时前",
        stance: "neutral",
        text: "希望这股风别只吹向“出片”的街角。真正的附近性，应该包括修鞋摊、旧书店和没有滤镜的日常。",
        tag: "公共空间",
        likes: 431,
        score: 0.18,
      },
    ],
    "ai-photo": [
      {
        user: "@旧相册",
        platform: "微博",
        time: "1 小时前",
        stance: "support",
        text: "把外婆唯一一张照片修清楚了，她年轻时候的样子我从来没见过。技术有风险，但这一刻对我来说很重要。",
        tag: "情感记忆",
        likes: 1567,
        score: 0.71,
      },
      {
        user: "@像素之外",
        platform: "知乎",
        time: "3 小时前",
        stance: "question",
        text: "问题不是修复，而是上传之后数据去了哪里。如果默认拿去做模型训练，那这就是一次不对等的授权。",
        tag: "数据合规",
        likes: 1102,
        score: -0.51,
      },
    ],
    "scenic-booking": [
      {
        user: "@带爸妈旅行",
        platform: "微博",
        time: "22 分钟前",
        stance: "question",
        text: "预约本身没问题，但不能把不会用手机的人挡在门外。现场连个引导的人都没有，这才是最让人生气的。",
        tag: "数字鸿沟",
        likes: 2043,
        score: -0.77,
      },
      {
        user: "@周末去山里",
        platform: "抖音",
        time: "35 分钟前",
        stance: "neutral",
        text: "限流可以理解，但规则要提前说清楚。临时放票、窗口缩减，换谁都要排队。",
        tag: "流程透明",
        likes: 687,
        score: -0.24,
      },
    ],
    "digital-elders": [
      {
        user: "@教妈妈用手机",
        platform: "微博",
        time: "3 小时前",
        stance: "support",
        text: "我妈现在会自己挂号了，秘诀就是把步骤写在纸上贴在冰箱上。别嫌他们慢，我们也会有跟不上的一天。",
        tag: "代际互助",
        likes: 1188,
        score: 0.62,
      },
      {
        user: "@适老化观察",
        platform: "新闻",
        time: "6 小时前",
        stance: "neutral",
        text: "比起教老人用手机，更重要的是保留线下通道。技术应该多一个选项，而不是少一条路。",
        tag: "公共服务",
        likes: 744,
        score: 0.34,
      },
    ],
    "micro-major": [
      {
        user: "@人文实验室",
        platform: "知乎",
        time: "5 小时前",
        stance: "support",
        text: "我学的是历史，现在用数据分析地方档案。编程没有取代人文训练，反而让我能问出以前问不了的问题。",
        tag: "跨学科",
        likes: 932,
        score: 0.58,
      },
      {
        user: "@毕业倒计时",
        platform: "微博",
        time: "8 小时前",
        stance: "question",
        text: "别又把就业焦虑包装成课程改革。先把课上好，再谈什么复合型人才。",
        tag: "课程质量",
        likes: 506,
        score: -0.28,
      },
    ],
    "short-drama": [
      {
        user: "@跨文化观察",
        platform: "知乎",
        time: "4 小时前",
        stance: "neutral",
        text: "海外观众喜欢的可能恰恰是套路的爽感。文化输出不是一个单向的“讲好故事”，而是双方各取所需。",
        tag: "跨文化传播",
        likes: 621,
        score: 0.16,
      },
      {
        user: "@镜头背面",
        platform: "B站",
        time: "7 小时前",
        stance: "question",
        text: "如果出海的全是霸总和逆袭，那被固化的就不只是外国人对我们的想象，也包括我们对自己的想象。",
        tag: "刻板印象",
        likes: 889,
        score: -0.37,
      },
    ],
    "night-school": [
      {
        user: "@下班去捏陶",
        platform: "小红书",
        time: "2 小时前",
        stance: "support",
        text: "夜校最打动我的是没有 KPI。大家就是来玩泥巴的，做得丑也很开心。",
        tag: "情绪价值",
        likes: 1344,
        score: 0.69,
      },
      {
        user: "@公共文化笔记",
        platform: "新闻",
        time: "5 小时前",
        stance: "neutral",
        text: "热度是好事，但别只盯着年轻人。公共文化服务要接住的，是不同年龄、不同支付能力的人。",
        tag: "服务供给",
        likes: 488,
        score: 0.22,
      },
    ],
  };

  function normalizeComments(event) {
    const list = event.comments || fallbackComments[event.id] || [];
    return list.map((c) => ({ ...c }));
  }

  /* ---------- 通用评论生成，保证每个事件详情页都有内容 ---------- */
  function commentsFor(event) {
    const list = normalizeComments(event);
    if (list.length >= 4) return list;
    const pool = [
      {
        user: "@一页观察",
        platform: "微博",
        time: "2 小时前",
        stance: "question",
        text: `“${event.title.slice(0, 14)}…”这件事，关键还是执行细节。方向可以讨论，但别让一线的人为难。`,
        tag: event.keywords[0],
        likes: 376,
        score: -0.31,
      },
      {
        user: "@慢半拍",
        platform: "知乎",
        time: "4 小时前",
        stance: "neutral",
        text: "信息还不完整，先让事实多飞一会儿。现在急着站队，最后大概率会被反转。",
        tag: "观望",
        likes: 289,
        score: 0.06,
      },
      {
        user: "@人间观察簿",
        platform: "小红书",
        time: "6 小时前",
        stance: "support",
        text: `愿意把${event.category}问题拿出来讨论，本身是好事。希望后续能看到更具体的方案，而不是停在口号。`,
        tag: "建设性",
        likes: 214,
        score: 0.38,
      },
    ];
    const merged = [...list];
    for (const c of pool) {
      if (merged.length >= 4) break;
      if (!merged.some((x) => x.stance === c.stance)) merged.push({ ...c });
    }
    while (merged.length < 4) merged.push({ ...pool[merged.length % pool.length] });
    return merged;
  }

  const alerts = [
    {
      id: "alert-1",
      level: "red",
      levelLabel: "红色预警",
      priority: "P1",
      eventId: "scenic-booking",
      title: "景区预约制调整引发负面情绪激增",
      trigger: "负面声量 30 分钟内上升 42%，超过红色阈值 30%",
      time: "今天 15:42",
      status: "pending",
      owner: "林知遥",
      metrics: [
        { label: "负面增幅", value: "+42%" },
        { label: "传播速度", value: "4.6×" },
        { label: "覆盖平台", value: "3 个" },
      ],
    },
    {
      id: "alert-2",
      level: "orange",
      levelLabel: "橙色预警",
      priority: "P2",
      eventId: "phone-class",
      title: "“无手机课堂”立场对立指数升高",
      trigger: "质疑声量占比 38%，立场对立指数达到 0.71",
      time: "今天 14:18",
      status: "pending",
      owner: "林知遥",
      metrics: [
        { label: "质疑占比", value: "38%" },
        { label: "对立指数", value: "0.71" },
        { label: "意见领袖", value: "18 位" },
      ],
    },
    {
      id: "alert-3",
      level: "yellow",
      levelLabel: "黄色预警",
      priority: "P3",
      eventId: "ai-photo",
      title: "“隐私边界”关键词异常升温",
      trigger: "隐私相关讨论 6 小时内增长 180%，暂未形成跨平台扩散",
      time: "今天 12:50",
      status: "watching",
      owner: "林知遥",
      metrics: [
        { label: "关键词增幅", value: "+180%" },
        { label: "情绪倾向", value: "偏负" },
        { label: "涉及平台", value: "2 个" },
      ],
    },
    {
      id: "alert-4",
      level: "orange",
      levelLabel: "橙色预警",
      priority: "P2",
      eventId: "short-drama",
      title: "“刻板印象”议题向跨文化讨论扩散",
      trigger: "知乎高赞回答进入微博热榜，议题关联度上升",
      time: "昨天 22:06",
      status: "watching",
      owner: "林知遥",
      metrics: [
        { label: "跨平台扩散", value: "2 个" },
        { label: "高赞内容", value: "6 条" },
        { label: "风险等级", value: "中" },
      ],
    },
    {
      id: "alert-5",
      level: "yellow",
      levelLabel: "黄色预警",
      priority: "P3",
      eventId: "citywalk",
      title: "商业化内容占比短时上升",
      trigger: "营销账号占比超过 25%，触发内容生态观察规则",
      time: "昨天 18:30",
      status: "closed",
      owner: "林知遥",
      metrics: [
        { label: "营销占比", value: "26%" },
        { label: "已处置", value: "1 天" },
        { label: "当前状态", value: "回落" },
      ],
    },
  ];

  const sourceList = [
    { name: "微博", count: 488840, share: 38, status: "正常", latency: "1.2s", tone: "weibo" },
    { name: "抖音", count: 308741, share: 24, status: "正常", latency: "2.4s", tone: "douyin" },
    { name: "小红书", count: 180099, share: 14, status: "正常", latency: "1.8s", tone: "xhs" },
    { name: "知乎", count: 128642, share: 10, status: "正常", latency: "2.1s", tone: "zhihu" },
    { name: "新闻客户端", count: 115778, share: 9, status: "正常", latency: "3.6s", tone: "news" },
    { name: "B 站", count: 64321, share: 5, status: "正常", latency: "2.8s", tone: "bili" },
  ];

  const pipeline = [
    { n: "01", title: "热搜聚合", tech: "公开热搜 API · 定时任务", desc: "每小时拉取公开热搜榜，保留榜单快照、来源与抓取时间。" },
    { n: "02", title: "清洗去重", tech: "规则 · SimHash", desc: "过滤广告与重复转载，统一文本与互动量口径。" },
    { n: "03", title: "事件聚类", tech: "BERTopic · LLM", desc: "将碎片内容聚合为可追踪的事件，并生成事件摘要。" },
    { n: "04", title: "情感与立场", tech: "RoBERTa · Prompt · CSV", desc: "对用户上传的评论 CSV 做情感、立场与核心叙事分析。" },
    { n: "05", title: "态势研判", tech: "指标体系 · RAG", desc: "结合传播速度、平台结构与历史基线判断风险。" },
    { n: "06", title: "预警与简报", tech: "规则引擎 · LLM", desc: "触发分级预警，生成可供人工复核的研判简报。" },
  ];

  const models = [
    { icon: "target", title: "事件抽取", desc: "从多平台碎片文本中聚类事件、抽取要素并生成一句话摘要。", tag: "LLM + 向量聚类", value: "92%" },
    { icon: "heart", title: "细粒度情感", desc: "区分正面、中性、负面，并识别愤怒、担忧、共情等细分情绪。", tag: "RoBERTa + LLM", value: "88%" },
    { icon: "users", title: "立场识别", desc: "判断支持、中立、质疑三类立场，辅助识别舆论场中的叙事框架。", tag: "Prompt 分类", value: "85%" },
    { icon: "sparkles", title: "态势研判", desc: "融合传播指标与历史案例，生成风险等级、趋势判断与回应建议。", tag: "RAG + 规则", value: "91%" },
  ];

  const keywords = [
    { word: "无手机课堂", weight: 100 },
    { word: "城市漫步", weight: 86 },
    { word: "数字遗民", weight: 72 },
    { word: "夜校热", weight: 64 },
    { word: "预约制", weight: 58 },
    { word: "形式主义", weight: 54 },
    { word: "适老化", weight: 48 },
    { word: "松弛感", weight: 44 },
    { word: "隐私边界", weight: 40 },
    { word: "文化输出", weight: 36 },
    { word: "微专业", weight: 32 },
    { word: "公共空间", weight: 28 },
    { word: "成人自主权", weight: 24 },
    { word: "数字鸿沟", weight: 20 },
  ];

  /* ---------- 趋势数据 ---------- */
  function hashSeed(str) {
    let h = 2166136261;
    for (let i = 0; i < str.length; i++) {
      h ^= str.charCodeAt(i);
      h = Math.imul(h, 16777619);
    }
    return h >>> 0;
  }

  function rng(seed) {
    let t = seed >>> 0;
    return function () {
      t += 0x6d2b79f5;
      let r = Math.imul(t ^ (t >>> 15), 1 | t);
      r ^= r + Math.imul(r ^ (r >>> 7), 61 | r);
      return ((r ^ (r >>> 14)) >>> 0) / 4294967296;
    };
  }

  function labelsFor(range) {
    const n = range === "24h" ? 24 : range === "7d" ? 7 : 30;
    const labels = [];
    for (let i = n - 1; i >= 0; i--) {
      if (range === "24h") {
        const d = new Date(now.getTime() - i * 3600000);
        labels.push(`${pad(d.getHours())}:00`);
      } else {
        const d = new Date(now.getTime() - i * DAY);
        labels.push(shortDate(d));
      }
    }
    return labels;
  }

  function makeTrend(range, seedKey, opts = {}) {
    const n = range === "24h" ? 24 : range === "7d" ? 7 : 30;
    const rand = rng(hashSeed(seedKey + range));
    const labels = labelsFor(range);
    const base = opts.base || (range === "24h" ? 4.7 : range === "7d" ? 112 : 126);
    const peakAt = opts.peakAt == null ? Math.floor(n * 0.72) : opts.peakAt;
    const total = [];
    const negative = [];
    for (let i = 0; i < n; i++) {
      const wave = Math.sin((i / n) * Math.PI * 2 - 1.2) * 0.2;
      const peak = Math.exp(-Math.pow((i - peakAt) / (n * 0.11), 2)) * 0.62;
      const noise = (rand() - 0.5) * 0.16;
      let v = base * (1 + wave + peak + noise);
      v = Math.max(base * 0.46, v);
      const negRatio = (opts.negativeRatio || 0.185) + Math.sin(i * 0.8) * 0.026 + (rand() - 0.5) * 0.02;
      total.push(Math.round(v * 10) / 10);
      negative.push(Math.round(v * Math.max(0.08, negRatio) * 10) / 10);
    }
    const sum = total.reduce((a, b) => a + b, 0);
    const peak = Math.max(...total);
    const peakIndex = total.indexOf(peak);
    return { labels, total, negative, sum, peak, peakIndex };
  }

  const overviewTrends = {
    "24h": makeTrend("24h", "dashboard", { peakAt: 20 }),
    "7d": makeTrend("7d", "dashboard", { peakAt: 5 }),
    "30d": makeTrend("30d", "dashboard", { peakAt: 22 }),
  };

  const overview = {
    volume: 1286420,
    volumeDelta: 12.4,
    negative: 18.6,
    negativeDelta: -2.1,
    active: 24,
    activeDelta: 3,
    health: 82,
    healthLabel: "总体平稳",
    positive: 24,
    neutral: 57.4,
    scanned: 1286420,
    pendingAlerts: 2,
    lastSync: "23:00 整点",
  };

  const reports = [
    { id: "r-1", offset: 0, title: "今日舆情日报", period: "近 24 小时", status: "已生成" },
    { id: "r-2", offset: -1, title: "每日舆情日报", period: "12 月 2 日", status: "已生成" },
    { id: "r-3", offset: -2, title: "每日舆情日报", period: "12 月 1 日", status: "已生成" },
    { id: "r-4", offset: -7, title: "教育议题专题简报", period: "近 7 日", status: "已生成" },
  ].map((r) => {
    const d = dateOffset(r.offset);
    return {
      ...r,
      date: monthDay(d),
      dateShort: shortDate(d),
      weekday: "星期" + "日一二三四五六"[d.getDay()],
      issue: String(128 + Math.round((now - d) / DAY)).padStart(3, "0"),
    };
  });

  window.GuanlanMock = {
    events,
    alerts,
    sources: sourceList,
    pipeline,
    models,
    keywords,
    overview,
    overviewTrends,
    reports,
    commentsFor,
    makeTrend,
    dateOffset,
    monthDay,
    shortDate,
    getEvent(id) {
      return events.find((e) => e.id === id);
    },
    getAlert(id) {
      return alerts.find((a) => a.id === id);
    },
  };
})();
