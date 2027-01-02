# 混合专家（MoE）基础

> 资料说明：本文件是项目组为课程大作业自编的复习提纲，不是课程官方讲义，用于公开仓库中的检索演示。内容参考 Shazeer 等人的稀疏门控专家论文和 Switch Transformers 论文。

## 1. 什么是混合专家

混合专家（Mixture of Experts，MoE）用多个并行的专家网络替代（或扩展）Transformer
中的前馈网络 FFN。每个专家可以有自己的参数，由路由器（router）决定每个 token
使用哪些专家。MoE 的主要动机是在不把每个 token 的所有参数都算一遍的前提下，
增加模型的总参数量。

## 2. 稀疏路由

对输入 token x，路由器先计算各专家的路由分数，常见做法是：

　　h(x) = W_r x

　　g(x) = softmax(h(x))

然后只保留分数最高的 k 个专家，k 通常取 1 或 2。设选中的专家集合为 TopK，
该层的输出可以写成各专家输出的加权和：

　　y = sum_{i in TopK} g_i(x) * E_i(x)

其中 E_i 是第 i 个专家，g_i(x) 是路由器给该专家的门控权重。某些实现会在
选中的 k 个专家之间重新归一化权重，具体细节取决于实现。未被选中的专家不参与
该 token 的前向计算，这就是“稀疏”的含义。

## 3. 负载均衡辅助损失

如果路由器总是偏向少数几个专家，就会出现“路由坍塌”：热门专家承担过多 token，
其他专家几乎得不到训练。为缓解这个问题，训练目标中通常会加入负载均衡辅助损失。

一种常见形式的辅助损失衡量不同专家实际接收的 token 比例与路由器给它们的平均
概率之间的关系，并乘以一个较小的系数。它鼓励各个专家接收的 token 更加均衡，
降低路由坍塌和热门专家过载的风险。需要注意，辅助损失是一种训练正则项，不能
保证每个专家严格均衡，也不能单独保证模型效果。

## 4. 总参数与激活参数

MoE 常被用来区分“模型总参数量”和“每个 token 的激活参数量”。假设有 E 个参数
规模相同的专家，每个 token 只选 top-k 个专家，并且暂时忽略注意力层、路由器和
共享参数，那么该 token 激活的专家参数占全部专家参数的比例是：

　　k / E

例如 E = 8、k = 2 时，比例为 `2 / 8 = 0.25`，即 25%。如果 k = 1，则比例为
`1 / 8 = 0.125`，即 12.5%。实际模型的完整参数量还要加上注意力层、路由器、
嵌入层和其他共享组件，所以这个比例只是在“专家参数”范围内的简化计算。

## 参考

- Noam Shazeer et al. *Outrageously Large Neural Networks: The Sparsely-Gated
  Mixture-of-Experts Layer*. ICLR 2017. https://arxiv.org/abs/1701.06538
- William Fedus, Barret Zoph, Noam Shazeer. *Switch Transformers: Scaling to
  Trillion Parameter Models with Simple and Efficient Sparsity*. 2022.
  https://arxiv.org/abs/2101.03961
