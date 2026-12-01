### Colours highlight, clusters group

```flowchart
digraph {
  subgraph cluster_prep { label="Preparation";
    sample [label="Sample"];
    dissolve [label="Dissolve"];
  }
  measure [label="Measure", class=orange];
  check [label="Converged?", class=red];
  report [label="Report", class=green];
  model [label="Model", class=purple];
  sample -> dissolve -> measure -> check;
  check -> measure [label="no", class=red];
  check -> report [label="yes", class=green];
  model -> check [class=purple];
}
```
