window.HP = {
  headline: {
    g3d: 74.55,
    g3dPublishedFT: 49.6,
    g3dReproFT: 55.6,
    altiReproFT: 27.8,
    altiFT: 41.3,
    alti: 72.55,
    altiCI: [ 70.98, 74.09 ],
    altiCH: 72.42,
    altiFR: 72.69,
    bestImageGain: 10.49,
    bestImageGainCI: [ 8.31, 12.74 ],
    groundGain: 11.56,
    groundGainCI: [ 10.41, 12.72 ],
    viperGap: -16.37,
    visprogGap: -13.19,
    bankQ: 2889,
    bankTiles: 120,
    bankAreas: 12,
    devQ: 596,
    devTiles: 24
  },
  finding: [ {
    key: "const",
    label: "Constant answer per type",
    acc: 32.953,
    ci: [ 31.28, 34.64 ],
    group: "base"
  }, {
    key: "ftG3d",
    label: "Fine-tuned on Geo3DVQA",
    acc: 27.795,
    ci: [ 26.12, 29.46 ],
    group: "trained",
    note: "Qwen2.5-VL-7B, Geo3DVQA recipe; CH 27.5, FR 28.1"
  }, {
    key: "ftAlti",
    label: "Fine-tuned on AltiBench-CH",
    acc: 41.329,
    ci: [ 39.4, 43.32 ],
    group: "trained",
    note: "Qwen2.5-VL-7B on 3,357 training questions; CH 41.7, FR 41.0"
  }, {
    key: "spacethinker",
    label: "SpaceThinker",
    acc: 22.568,
    ci: [ 21.15, 23.98 ],
    group: "trained",
    note: "spatial specialist"
  }, {
    key: "earthdial",
    label: "EarthDial",
    acc: 19.003,
    ci: [ 17.66, 20.32 ],
    group: "rs"
  }, {
    key: "geochat",
    label: "GeoChat",
    acc: 12.565,
    ci: [ 11.66, 13.52 ],
    group: "rs"
  }, {
    key: "q25",
    label: "Qwen2.5-VL-7B",
    acc: 27.864,
    ci: [ 26.37, 29.36 ],
    group: "img"
  }, {
    key: "q3_8",
    label: "Qwen3-VL-8B",
    acc: 30.183,
    ci: [ 28.42, 32 ],
    group: "img"
  }, {
    key: "q3_32",
    label: "Qwen3-VL-32B",
    acc: 37.66,
    ci: [ 36.04, 39.29 ],
    group: "img"
  }, {
    key: "q36_27",
    label: "Qwen3.6-27B",
    acc: 41.848,
    ci: [ 39.61, 44.07 ],
    group: "img"
  }, {
    key: "q36_35",
    label: "Qwen3.6-35B-A3B",
    acc: 41.295,
    ci: [ 39.46, 43.12 ],
    group: "img"
  }, {
    key: "glm45v",
    label: "GLM-4.5V",
    acc: 37.383,
    ci: [ 35.63, 39.15 ],
    group: "img"
  }, {
    key: "glm53",
    label: "GLM-5.3-Flash",
    acc: 41.641,
    ci: [ 39.73, 43.55 ],
    group: "img"
  }, {
    key: "gemma26",
    label: "Gemma 4 26B-A4B",
    acc: 40.983,
    ci: [ 39.1, 42.83 ],
    group: "img"
  }, {
    key: "gemma31",
    label: "Gemma 4 31B",
    acc: 45.067,
    ci: [ 43.11, 47.03 ],
    group: "img"
  }, {
    key: "nemotron",
    label: "Nemotron 3.5 Super VL",
    acc: 40.014,
    ci: [ 38.02, 41.95 ],
    group: "img"
  }, {
    key: "q37",
    label: "Qwen3.7-Plus",
    acc: 47.802,
    ci: [ 45.91, 49.65 ],
    group: "prop"
  }, {
    key: "gemini",
    label: "Gemini 3.8 Flash",
    acc: 62.063,
    ci: [ 60.18, 63.94 ],
    group: "prop",
    note: "CH 62.6, FR 61.5; HeightProg minus it: +10.5 [8.3, 12.7]"
  }, {
    key: "gptImg",
    label: "GPT-6.1 Terra",
    acc: 60.194,
    ci: [ 58.59, 61.7 ],
    group: "prop",
    note: "CH 60.3, FR 60.1; HeightProg minus it: +12.4 [10.2, 14.5]"
  }, {
    key: "visprog",
    label: "VisProg-style, our sensors",
    acc: 59.363,
    ci: [ 57.67, 61.03 ],
    group: "prog",
    note: "same writer, layers and functions as a step list; HeightProg minus it: +13.2 [12.1, 14.3]"
  }, {
    key: "viper",
    label: "ViperGPT-style, our sensors",
    acc: 56.179,
    ci: [ 54.39, 57.92 ],
    group: "prog",
    note: "same writer, layers and functions in free Python; HeightProg minus it: +16.4 [15.0, 17.8]"
  }, {
    key: "ours",
    label: "HeightProg (ours)",
    acc: 72.551,
    ci: [ 70.98, 74.09 ],
    group: "prog",
    ours: true,
    note: "CH 72.4, FR 72.7; a 4B writer"
  }, {
    key: "q4bText",
    label: "Qwen3-4B + measurements, text only",
    acc: 62.686,
    ci: [ 60.99, 64.37 ],
    group: "meas",
    note: "our 4B writer reading the measurements as text; HeightProg minus it: +9.9 [8.6, 11.1]"
  }, {
    key: "q25Meas",
    label: "Qwen2.5-VL-7B + measurements",
    acc: 66.355,
    ci: [ 64.55, 68.15 ],
    group: "meas",
    note: "reads every quantity our functions compute for the options; HeightProg minus it: +6.2 [4.9, 7.5]"
  }, {
    key: "q3Meas",
    label: "Qwen3-VL-8B + measurements",
    acc: 57.252,
    ci: [ 55.6, 58.93 ],
    group: "meas",
    note: "HeightProg minus it: +15.3 [13.7, 16.9]"
  }, {
    key: "gptHeights",
    label: "GPT-6.1 Terra + heights only",
    acc: 63.344,
    ci: [ 61.75, 64.93 ],
    group: "meas",
    note: "heights and ground elevations as text; HeightProg minus it: +9.2 [7.2, 11.2]"
  }, {
    key: "gptMaps",
    label: "GPT-6.1 Terra + height maps as images",
    acc: 63.448,
    ci: [ 61.66, 65.22 ],
    group: "meas",
    note: "HeightProg minus it: +9.1 [7.0, 11.1]"
  }, {
    key: "gptMeas",
    label: "GPT-6.1 Terra + measurements",
    acc: 74.213,
    ci: [ 72.6, 75.8 ],
    group: "meas",
    note: "CH 72.8, FR 75.7; HeightProg minus it: -1.7 [-2.5, -0.8]"
  }, {
    key: "oursRef",
    label: "HeightProg on reference maps",
    acc: 90.758,
    ci: [ 89.79, 91.75 ],
    group: "ref",
    ours: true,
    note: "CH 90.2, FR 91.4"
  } ],
  types: [ {
    t: "T1",
    q: "Mean building height",
    ours: 87.6,
    vlm: 87.6,
    n: 161
  }, {
    t: "T2",
    q: "Tallest building",
    ours: 64.8,
    vlm: 64.8,
    n: 210
  }, {
    t: "T3",
    q: "Mean tree height",
    ours: 19.3,
    vlm: 36.1,
    n: 238
  }, {
    t: "T4",
    q: "Tree canopy share",
    ours: 74.6,
    vlm: 76.7,
    n: 240
  }, {
    t: "T5",
    q: "Building share",
    ours: 95.8,
    vlm: 95.8,
    n: 120
  }, {
    t: "T6",
    q: "Most built-up region",
    ours: 98.9,
    vlm: 98.9,
    n: 89
  }, {
    t: "T7",
    q: "Number of buildings",
    ours: 69.8,
    vlm: 64.9,
    n: 205
  }, {
    t: "T8",
    q: "Largest building volume",
    ours: 93.6,
    vlm: 91.7,
    n: 218
  }, {
    t: "T9",
    q: "Sky view factor at a point",
    ours: 43.3,
    vlm: 43.3,
    n: 240
  }, {
    t: "T10",
    q: "Most open sky",
    ours: 86.6,
    vlm: 87,
    n: 239
  }, {
    t: "T11",
    q: "Best roof for solar",
    ours: 49.4,
    vlm: 50,
    n: 180
  }, {
    t: "T12",
    q: "Lowest ground",
    ours: 98.3,
    vlm: 98.7,
    n: 229,
    ground: true
  }, {
    t: "T13",
    q: "Order by slope",
    ours: 67.7,
    vlm: 74,
    n: 223,
    ground: true
  }, {
    t: "T14",
    q: "Ground elevation",
    ours: 96.7,
    vlm: 95,
    n: 60,
    ground: true
  }, {
    t: "T15",
    q: "Line of sight",
    ours: 88.6,
    vlm: 89,
    n: 237
  } ],
  hazard: [ {
    label: "VisProg-style step list, AltiBench",
    d: -13.19,
    ci: [ -14.26, -12.12 ]
  }, {
    label: "ViperGPT-style free Python, AltiBench",
    d: -16.37,
    ci: [ -17.77, -14.96 ]
  }, {
    label: "VisProg-style step list, Geo3DVQA",
    d: -36.34,
    ci: [ -37.18, -35.46 ]
  }, {
    label: "ViperGPT-style free Python, Geo3DVQA",
    d: -2.66,
    ci: [ -3.03, -2.31 ]
  }, {
    label: "ViperGPT-style, street level",
    d: -1.57,
    ci: [ -2.68, -.5 ]
  } ],
  law: {
    rhoCH: .94,
    rhoG3D: .96,
    maeCH: 6.9,
    maeG3D: 7.5,
    groundWithin: [ 99, 81, 100 ],
    groundFull: [ 29, 18, 0 ],
    groundMeasured: [ 26, 18, 0 ]
  },
  cost: [ {
    stage: "Sensors",
    per: "23 s per 1 km tile"
  }, {
    stage: "Writing and running a program",
    per: "0.19 s per question"
  } ],
  g3d: {
    bars: [ {
      label: "Constant answer per category",
      acc: 29.3,
      group: "base"
    }, {
      label: "Qwen2.5-VL-7B fine-tuned, published",
      acc: 49.6,
      group: "trained",
      note: "as reported by the Geo3DVQA authors"
    }, {
      label: "Qwen2.5-VL-7B fine-tuned, reproduced",
      acc: 55.6,
      group: "trained",
      note: "trained on the 100K Geo3DVQA training questions"
    }, {
      label: "GPT-4o, published",
      acc: 28.6,
      group: "img",
      note: "as reported by the Geo3DVQA authors"
    }, {
      label: "Gemini-2.5-Flash, published",
      acc: 33,
      group: "img",
      note: "as reported by the Geo3DVQA authors"
    }, {
      label: "Qwen2.5-VL-7B",
      acc: 25.1,
      group: "img"
    }, {
      label: "Qwen3-VL-8B",
      acc: 25.2,
      group: "img"
    }, {
      label: "Qwen3.6-35B-A3B",
      acc: 41,
      group: "img"
    }, {
      label: "Qwen3.6-27B",
      acc: 41.3,
      group: "img"
    }, {
      label: "GPT-6.1 Terra",
      acc: 56.6,
      group: "img",
      note: "HeightProg minus it: +18.0 [16.7, 19.2]"
    }, {
      label: "HeightProg (ours)",
      acc: 74.55,
      ci: [ 73.3, 75.8 ],
      ours: true,
      group: "prog"
    } ],
    cols: [ "Constant", "Fine-tuned 7B, repr.", "Qwen3.6-27B", "GPT-6.1 Terra", "VisProg-style", "ViperGPT-style", "HeightProg" ],
    groups: [ [ "", 4 ], [ "Image only", 2 ], [ "Programs over our sensors", 3 ] ],
    cats: [ [ "SVF value", 999, 24.8, 46.5, 22.4, 46.8, 55.1, 55.3, 60.3 ], [ "Region ranking", 999, 17.2, 51.6, 55.9, 82, 86.5, 74.9, 86.5 ], [ "Regional SVF variability", 662, 34.7, 57.4, 40.8, 55.3, 78.7, 78.7, 78.7 ], [ "Sun exposure", 999, 24.5, 51.4, 48.8, 66, 76.5, 76.5, 76.5 ], [ "Height average", 666, 35.4, 44, 11, 15.6, 29.6, 91.7, 98.9 ], [ "Highest region", 666, 26.3, 42.8, 37.1, 47.7, 86.9, 86.9, 86.9 ], [ "Land use", 666, 16.2, 59.6, 18, 14, null, null, 16.2 ], [ "Land-cover type", 993, 71.9, 88.9, 51.9, 61.3, null, null, 71.9 ], [ "Openness", 999, 24.1, 62.8, 55.7, 79, 0, 89.5, 89.9 ], [ "Sky visibility", 999, 24.1, 63.4, 50.4, 71.2, 21.6, 76.9, 77.4 ], [ "Building density", 585, 26.3, 53.8, 51.1, 69.4, 0, 82.7, 83.1 ], [ "Visibility range", 999, 23.2, 38.4, 37.2, 44.7, 0, 65.8, 66.1 ] ],
    totals: [ [ "Ten program categories", 8573, 25.4, 51.4, 41.9, 59.3, 43.1, 76.7, 79.4 ], [ "All 12 categories", 10232, 29.3, 55.6, 41.3, 56.6, null, null, 74.6 ] ]
  },
  street: {
    bars: [ {
      label: "Qwen2.5-VL-7B, image only",
      acc: 49.9,
      ci: [ 46.64, 53.17 ],
      group: "img"
    }, {
      label: "Qwen3-VL-8B, image only",
      acc: 63.65,
      ci: [ 60.53, 66.84 ],
      group: "img"
    }, {
      label: "Qwen3.6-27B, image only",
      acc: 67.5,
      group: "img"
    }, {
      label: "GPT-6.1 Terra, image only",
      acc: 68,
      group: "img",
      note: "HeightProg minus it: +14.0 [10.4, 17.7]"
    }, {
      label: "Qwen2.5-VL-7B + measurements",
      acc: 74.75,
      ci: [ 71.78, 77.59 ],
      group: "meas",
      note: "reads every quantity the scene functions compute on the same depth points"
    }, {
      label: "Qwen3-VL-8B + measurements",
      acc: 78.29,
      ci: [ 75.38, 81.06 ],
      group: "meas",
      note: "HeightProg minus it: +3.7 [2.0, 5.5]"
    }, {
      label: "GPT-6.1 Terra + measurements",
      acc: 82.2,
      group: "meas",
      note: "level with HeightProg; difference [-1.1, +0.8]"
    }, {
      label: "ViperGPT-style, same functions",
      acc: 80.45,
      ci: [ 77.66, 83.18 ],
      group: "meas",
      note: "same writer in free Python; the answer string is formed by its own code"
    }, {
      label: "HeightProg (ours)",
      acc: 82.02,
      ci: [ 79.26, 84.68 ],
      ours: true,
      group: "meas"
    } ],
    full: {
      cols: [ "Qualitative", "Quantitative", "All" ],
      rows: [ {
        name: "SpatialRGPT-VILA-1.5-8B",
        ft: true,
        pub: true,
        v: [ 92.7, 62.7, null ]
      }, {
        name: "SpatialReasoner-R1 8B",
        ft: true,
        pub: true,
        v: [ 95.6, 77.3, null ]
      }, {
        name: "Qwen2.5-VL-7B, image only",
        v: [ 72.2, 29.5, 49.9 ]
      }, {
        name: "Qwen3-VL-8B, image only",
        v: [ 84.8, 44.4, 63.7 ]
      }, {
        name: "Qwen3.6-27B, image only",
        v: [ 90.9, 46.1, 67.5 ]
      }, {
        name: "GPT-6.1 Terra, image only",
        v: [ 90.9, 47, 68 ]
      }, {
        name: "ViperGPT-style, our sensor",
        v: [ 88.9, 72.7, 80.5 ]
      }, {
        name: "HeightProg (ours)",
        ours: true,
        v: [ 92.6, 72.4, 82 ]
      }, {
        name: "Qwen3-VL-8B + measurements",
        v: [ 87, 70.3, 78.3 ]
      }, {
        name: "GPT-6.1 Terra + measurements",
        v: [ 93.6, 71.8, 82.2 ]
      } ]
    },
    matchedGain: 3.73,
    matchedGainCI: [ 2, 5.48 ],
    qualGain: 5.56,
    qualGainCI: [ 2.45, 8.73 ],
    quantGain: 2.07,
    quantGainCI: [ .74, 3.56 ],
    certified: 565,
    table: {
      cols: [ "Qualitative", "Direct", "Horizontal", "Vertical", "Width", "Height", "Direction" ],
      rows: [ {
        name: "GPT-4V",
        src: "published",
        v: [ 58.14, 29.7, 25.4, 33, 51.1, 68.4, 43.9 ]
      }, {
        name: "SpatialRGPT-VILA-1.5-8B (trained for this task)",
        src: "published",
        v: [ 92.69, 45.9, 68, 56.6, 48.9, 61.7, 95.3 ]
      }, {
        name: "SpatialReasoner-R1 fDPO 8B (trained)",
        src: "published",
        v: [ 95.59, 70.95, 72.13, 74.52, 80.45, 74.43, 94.39 ]
      }, {
        name: "Qwen3-VL-8B, image only",
        src: "ours-run",
        v: [ 84.77, 37.6, 39.5, 26.1, 37.5, 61.4, 60.8 ]
      }, {
        name: "HeightProg (ours, no training)",
        src: "ours",
        v: [ 92.59, 76.2, 80.2, 85.5, 46.9, 59.4, 94.9 ]
      } ]
    }
  },
  overview: {
    chGround: [ "T12", "T13", "T14", "T15" ],
    g3d: [ {
      s: "SVF",
      q: "Sky view factor of a region (value)",
      acc: 60.3,
      n: 999
    }, {
      s: "Sun",
      q: "Region with the most sun",
      acc: 76.5,
      n: 999
    }, {
      s: "Rank",
      q: "Rank regions by sky view",
      acc: 86.5,
      n: 999
    }, {
      s: "Var",
      q: "Most uniform sky view",
      acc: 78.7,
      n: 662
    }, {
      s: "Sky",
      q: "Point with the best sky view",
      acc: 77.4,
      n: 999
    }, {
      s: "Dense",
      q: "Densest urban area",
      acc: 83.1,
      n: 585
    }, {
      s: "Avg h",
      q: "Average height of a region",
      acc: 98.9,
      n: 666,
      ground: true
    }, {
      s: "Top",
      q: "Highest region",
      acc: 86.9,
      n: 666,
      ground: true
    }, {
      s: "Open",
      q: "Most open area",
      acc: 89.9,
      n: 999,
      ground: true
    }, {
      s: "View",
      q: "Point with the longest view",
      acc: 66.1,
      n: 999,
      ground: true
    } ],
    street: [ {
      s: "B/A",
      q: "Below / above",
      acc: 100,
      n: 87,
      vlm: 79.3
    }, {
      s: "L/R",
      q: "Left / right",
      acc: 100,
      n: 76,
      vlm: 93.4
    }, {
      s: "B/S",
      q: "Big / small",
      acc: 83.1,
      n: 77,
      vlm: 92.2
    }, {
      s: "T/S",
      q: "Tall / short",
      acc: 92.5,
      n: 80,
      vlm: 92.5
    }, {
      s: "W/T",
      q: "Wide / thin",
      acc: 93.8,
      n: 81,
      vlm: 79
    }, {
      s: "B/F",
      q: "Behind / in front",
      acc: 85.9,
      n: 85,
      vlm: 87.1
    }, {
      s: "Dist",
      q: "Distance",
      acc: 76.2,
      n: 101,
      vlm: 77.2
    }, {
      s: "Hor",
      q: "Horizontal distance",
      acc: 80.2,
      n: 86,
      vlm: 80.2
    }, {
      s: "Ver",
      q: "Vertical distance",
      acc: 85.5,
      n: 69,
      vlm: 71
    }, {
      s: "Wid",
      q: "Width",
      acc: 46.9,
      n: 96,
      vlm: 46.9
    }, {
      s: "Hgt",
      q: "Height",
      acc: 59.4,
      n: 101,
      vlm: 59.4
    }, {
      s: "Clock",
      q: "Clock direction",
      acc: 94.9,
      n: 79,
      vlm: 92.4
    } ]
  },
  compose: {
    all: {
      n: 379,
      pred: 83.1,
      ci: [ 79.5, 86.7 ],
      ref: 93.9,
      defined: 288
    },
    types: [ {
      name: "Largest tree volume",
      q: "Which of the regions below holds the largest total volume of tree canopy?",
      def: "pick_max(mean(TREE, o) * masked_mean(OBJECT_HEIGHT, TREE, o))",
      often: "pick_max(masked_mean(OBJECT_HEIGHT, TREE, o))",
      oftenN: "75 of 120",
      n: 120,
      pred: 74.2,
      ref: 85.8,
      defined: "43 / 120"
    }, {
      name: "Building cover minus tree cover",
      q: "Which region is the most built-up rather than green, i.e. has the largest building share minus tree share?",
      def: "pick_max(mean(BUILDING, o) - mean(TREE, o))",
      n: 120,
      pred: 95,
      ref: 100,
      defined: "120 / 120"
    }, {
      name: "Building to tree height ratio",
      q: "Which region has the highest ratio of mean building height to mean tree height?",
      def: "pick_max(masked_mean(OBJECT_HEIGHT, BUILDING, o) / masked_mean(OBJECT_HEIGHT, TREE, o))",
      often: "pick_max(masked_mean(OBJECT_HEIGHT, BUILDING, o) / masked_mean(TREE, TREE, o))",
      oftenN: "13 of 20",
      n: 20,
      pred: 80,
      ref: 70,
      defined: "6 / 20"
    }, {
      name: "Order by sky view minus slope",
      q: "Rank the regions by how open their sky is once steep ground is penalised, from best to worst.",
      def: "rank_desc(mean(SVF, o) - 0.02 * mean(SLOPE, o))",
      n: 119,
      pred: 80.7,
      ref: 100,
      defined: "119 / 119"
    } ]
  },
  degrees: [ {
    name: "Largest building volume",
    p: "pick_max(mean(BUILDING, o) * masked_mean(OBJECT_HEIGHT, BUILDING, o))",
    d: [ "mean(BUILDING) 0", "masked_mean(OBJECT_HEIGHT) 1", "product 1" ],
    stamp: "inv",
    word: "Scale-invariant",
    t: "A stretch multiplies every option's score alike, so the pick holds."
  }, {
    name: "Mean tree height",
    p: 'value(masked_mean(OBJECT_HEIGHT, TREE, o), step=1, unit="m")',
    d: [ "masked_mean(OBJECT_HEIGHT) 1", "value needs 0" ],
    stamp: "dep",
    word: "Depends on scale",
    t: "A height in metres moves with the stretch, so the answer rests on the sensor's scale."
  }, {
    name: "Mean tree height, a wrong program",
    p: 'value(mean(TREE, o) * 2.5, step=1, unit="m")',
    d: [ "mean(TREE) 0", "unit m" ],
    stamp: "err",
    word: "Caught",
    t: "An answer in metres that no stretch can move never read a height. The degrees expose 98 such tree-height programs on the test sets."
  } ],
  bench: {
    areas: [ {
      name: "Basel",
      q: 257,
      z: 299,
      lo: 245,
      hi: 416
    }, {
      name: "Lugano",
      q: 241,
      z: 416,
      lo: 270,
      hi: 1295
    }, {
      name: "Geneva",
      q: 254,
      z: 429,
      lo: 371,
      hi: 499
    }, {
      name: "Zurich",
      q: 256,
      z: 564,
      lo: 397,
      hi: 801
    }, {
      name: "Bern",
      q: 261,
      z: 576,
      lo: 481,
      hi: 733
    }, {
      name: "Davos",
      q: 214,
      z: 1837,
      lo: 1491,
      hi: 2425
    } ]
  }
};
