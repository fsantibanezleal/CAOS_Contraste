- Cases baked at the same time no longer lose their manifests: a case bake removes only its own staging folder (the shared one goes when
  it is empty), and a bake whose manifest did not reach its place fails and restores the case's folder, where it used to report success
  beside the manifest of the bake before (found by the second review of the unit gate inside the bake, with two interleaved bakes).
