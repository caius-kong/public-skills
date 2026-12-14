# 0010. `deadline` 不是收尾：还有未结算的工程师就不结束回合

`deadline` 只表示监督者自己设的 watch 窗口到期。它不是工程师的事件，也不是监督的终点。窗口到期后监督者在同一回合内带同一组 baseline 重新 watch；只要还有受监督的工程师在跑且尚未记为 blocked，结束回合就等于放弃它——外部 pane 里的工程师没有唤醒机制，没有人会替监督者重新进入 watch。真正修不动的停滞仍走 stall 那一行：记下 blocker 与部分成果，那个工程师就不在 watch 集合里了。同样，写给用户的一条进度说明不是收尾报告：说完继续 watch，监督不因此结束。

这条决定 2026-11-04 已经下过一次（[eval-log Round 2](../evals/eval-log.md)），当时写成了散文「终止条件只有两个」与「`deadline` 不是收尾条件」。2026-11-30 的英文重写（`e5eeeb37`）把它们删掉，只留下「If the engineer is still progressing, resume watching」——一句允许，没有禁止。2026-12-10 事故复现：监督者连续三次拿到 `deadline` / `STATUS: working`，写了一条进度汇报并以「等：任一工程师返回结果」结束回合，两个工程师在无人监督下跑完。

**Considered Options**: 只留散文，并在 `docs/acceptance.md` 立一条带 replay 载体的要求（采纳）；给 `herdr-watch.py` 加一行 `REWATCH:` 指令（放弃：脚本自己的契约是「judging what to do about it is the caller's job」，而且这行是同一规则的第二个副本）；用标记检查钉住句子存在（放弃：钉住措辞不钉住行为，改词就会逼人改检查，反而鼓励删句子）。

2026-12-11 的 A/B（旧文对新文，配置默认模型）两臂都得出「不许结束回合」——新鲜上下文里 §3 已经够推出这一条。所以这两句的价值不在教会读者，而在把一条要推断的规则变成可以直接对照的禁令：长上下文里已经写了一半汇报的监督者，能拿它自查，而不是自己发明一个「or report」的出口。
