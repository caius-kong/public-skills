---
name: eli5
description: Explain a topic like I'm a 5 year old. Use when the user types /eli5 <topic> or asks for a dead-simple picture explainer of how something works.
metadata:
  version: 1.0.0
  fork:
    description: Migrated from anthropics/claude-plugins-community eli5 plugin (MIT, Thariq Shihipar); generalized $ARGUMENTS and HTML artifact terminology for cross-agent use.
---

# eli5

Explain the topic the user asks about like they know nothing about it, using a self-contained HTML page with big pictures and few words.

Topic: the topic the user asks about
