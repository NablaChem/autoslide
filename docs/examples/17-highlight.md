### Highlight boxes

Kernel ridge regression fits the weights in closed form, so training reduces to one linear solve.

!!! :lightbulb: Central result
The cost of training is dominated by solving the linear system for the weights. For $N$ training points
this scales as $\mathcal{O}(N^3)$ in time and $\mathcal{O}(N^2)$ in memory, which limits plain KRR to
a few ten thousand points.

### Highlight boxes in columns

!!! Prediction
A prediction is a weighted sum over all training points,
$\hat y(\mathbf{x}_q) = \sum_{i=1}^{N} w_i\, k(\mathbf{x}_i, \mathbf{x}_q)$,
so each query costs $\mathcal{O}(N)$ once the weights are known.

-|-

Costs at a glance
- Training: one linear solve
- Prediction: one kernel row
- Memory: the full kernel matrix
