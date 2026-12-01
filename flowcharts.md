### A pipeline under the text

A short chain on a full-width slide runs left to right on its own

```flowchart:Labels have the size of plot axis labels
digraph {
  raw [label="Raw spectra"];
  clean [label="Baseline correction"];
  fit [label="Peak fit", class=blue];
  table [label="Peak table"];
  raw -> clean -> fit -> table;
}
```

- No rankdir given: autoslide lays it out both ways
- and keeps the one that fits unscaled with the least height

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

### In a column it runs top to bottom

- A longer chain does not fit as a row in a column
- So autoslide picks top to bottom, which fits without shrinking
- Text stays as large as on the full-width slide

-|-

```flowchart
digraph {
  a [label="Geometry"];
  b [label="Conformers"];
  c [label="DFT single points", class=blue];
  d [label="Boltzmann weights"];
  e [label="Spectrum"];
  a -> b -> c -> d -> e;
}
```

### Small charts stay small

- Ethanol is oxidised step by step
```flowchart
digraph {
  a [label="Ethanol"]; b [label="Acetaldehyde", class=orange]; c [label="Acetic acid"];
  a -> b [label="[O]"]; b -> c [label="[O]"];
}
```
- As a row it would be wider than the column, so it runs downwards

-|-

- A chain short enough for the column
```flowchart
digraph { x [label="Input", class=green]; y [label="Output"]; x -> y; }
```
- stays a row, with the same text size
