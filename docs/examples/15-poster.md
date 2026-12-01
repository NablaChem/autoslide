##### Machine Learning for Molecular Property Prediction
:author: E. Author, A. Collaborator
:email: author@uni-kassel.de
:affiliation: Universität Kassel
:linkright: uni-kassel.de/ml
:linkleft: nablachem.org

### Motivation ###

Predicting molecular properties from structure is a central challenge in computational chemistry.
Classical force fields are fast but inaccurate; quantum chemistry is accurate but expensive.

- Machine learning bridges the gap
- Train on quantum chemistry reference data
- Predict with near-quantum accuracy at force-field cost

-|-

```plot: Training cost vs. accuracy
import numpy as np

methods = ['Force\nfield', 'ML\nmodel', 'DFT', 'CCSD(T)']
cost    = [1, 10, 1e4, 1e7]
error   = [5.0, 0.15, 0.05, 0.01]

plt.scatter(cost, error, s=200, color='#0A2D64', zorder=5)
for m, x, y in zip(methods, cost, error):
    plt.annotate(m, (x, y), textcoords='offset points', xytext=(8, 4), fontsize=18)
plt.xscale('log')
plt.yscale('log')
plt.xlabel('Relative cost')
plt.ylabel('MAE (kcal/mol)')
```

=|=

### Model Architecture ###

The kernel ridge regression (KRR) model predicts energy $E$ from atomic positions $\mathbf{R}$:

$$\hat E(\mathbf{R}) = \sum_{i=1}^{N} w_i \, k(\mathbf{R}_i, \mathbf{R})$$
[[ \hat E ]] Predicted energy
[[ w_i ]] Model weights
[[ k(\mathbf{R}_i, \mathbf{R}) ]] Kernel between training config $i$ and query

---

| Hyperparameter | Value |
|---|---|
| Kernel | Matérn 5/2 |
| Regularization $\lambda$ | $10^{-10}$ |
| Training set size | 1 000 |
| Descriptor | SOAP |

### Benchmark Results ###

- MAE on QM9 test set: *0.12 kcal/mol*
- Training time: 4 min on a single CPU
- Prediction: $<1\,\mu$s per molecule

[*] All benchmarks run on Intel Xeon Gold 6130, 16 cores.

===

### Data and Descriptors ###

We use the QM9 dataset[^1] of 133 885 small organic molecules.
Atomic environments are encoded with SOAP descriptors[^2].

-|-

```schematic: SOAP descriptor pipeline
import numpy as np

steps = ['Atomic\npositions', 'Radial\nbasis', 'SOAP\nvector', 'Kernel\nmatrix']
x = np.arange(len(steps))
plt.barh(x, [1,1,1,1], color='#0A2D64', alpha=0.15, height=0.5)
for i, s in enumerate(steps):
    plt.text(0.5, i, s, ha='center', va='center', fontsize=20, color='#0A2D64', fontweight='bold')
plt.xlim(0, 1)
plt.ylim(-0.5, len(steps)-0.5)
```

[1] Ramakrishnan et al., *Sci. Data* 1, 140022 (2014).
[2] Bartók et al., *Phys. Rev. Lett.* 104, 136403 (2010).

=|=

### Conclusions ###

- KRR with SOAP descriptors achieves chemical accuracy on QM9
- Prediction cost is six orders of magnitude lower than CCSD(T)
- Open-source implementation available

### Future Work ###

- Extend to periodic systems (crystals, surfaces)
- Active learning to reduce training set size
- Uncertainty quantification via Gaussian processes
