### Schematics

```schematic: A double-well potential
xs = np.linspace(-2, 2, 200)
plt.plot(xs, xs**4 - 2 * xs**2)
plt.annotate("A", (-1, -1), xytext=(-1, -0.4), ha="center")
plt.annotate("B", (1, -1), xytext=(1, -0.4), ha="center")
plt.xlabel("Reaction coordinate")
plt.ylabel("Energy")
```
