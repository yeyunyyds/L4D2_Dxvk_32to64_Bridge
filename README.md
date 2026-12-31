# LDB v2.0 历史研发归档

[分支索引](branches.tsv) 保存原始分支名、完整提交 SHA 及研究分组。[PR 索引](pulls.tsv) 保存编号、来源分支和目标分支。
归档提交通过父提交保留各条研发历史。部分实验仅供研究，正式版请使用 v2.0.0 标签。

## 恢复单个分支

从索引找到完整 SHA。将下面的 SHA 和 BRANCH 替换为对应值。

```sh
git fetch origin archive/v2-research
git switch -c BRANCH SHA
git push origin BRANCH
```
