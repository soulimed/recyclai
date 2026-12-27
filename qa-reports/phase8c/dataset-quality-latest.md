# Phase 8C Dataset Quality Gates

**Generated:** 2026-12-19T09:00:31.302122+00:00
**Overall:** `passed`

## Statistics

- **paired_samples**: `897`
- **unique_boards**: `718`
- **annotated_boxes**: `29629`
- **class_distribution**: `{'integrated_circuit': 3300, 'resistor': 10030, 'capacitor': 10620, 'inductor': 325, 'connector': 1309, 'diode': 746, 'transistor': 756, 'other': 2543}`
- **classes_with_boxes**: `8`
- **splits**: `{'train': {'images': 714, 'labels': 714}, 'val': {'images': 92, 'labels': 92}, 'test': {'images': 91, 'labels': 91}}`
- **duplicate_image_groups**: `0`
- **near_duplicate_groups**: `0`
- **data_class**: `real_labelled`
- **provenance_present**: `True`
- **invalid_annotation_issues**: `0`

## Checks

- [PASS] `paired_samples` — {'value': 897, 'min': 50}
- [PASS] `unique_boards` — {'value': 718, 'min': 5}
- [PASS] `annotated_boxes` — {'value': 29629, 'min': 100}
- [PASS] `classes_with_boxes` — {'value': 8, 'min': 3}
- [PASS] `provenance` — {'present': True, 'path': 'PROVENANCE.json', 'data': {'schema_version': 'recyclai-vision-provenance-v1', 'dataset_version': 'kaggle-pcb-component-detection-consolidated-v1', 'title': 'PCB Component Detection Consolidated Dataset', 'license': 'Apache-2.0 (Kaggle card); upstream licenses NOT fully cleared', 'license_url': 'https://www.apache.org/licenses/LICENSE-2.0', 'rights_holder': 'Aggregator: aryanstein / Kaggle; see upstream sources', 'source_url': 'https://www.kaggle.com/datasets/aryanstein/pcb-component-detection-consolidated-dataset/versions/1', 'local_zip': 'C:\\Users\\MohamedSouli\\Downloads\\archive.zip', 'collection_method': 'Local import of operator-supplied Kaggle archive (components_data_uncropped). 22-class YOLO labels remapped onto RECYCLAI 8-class ontology.', 'annotator': 'Mixed upstream annotators (consolidated pack)', 'annotation_tool': 'Various (YOLO labels in pack)', 'upstream_sources': ['pcb-oriented-detection (Kaggle yuyi1005)', 'pcb-component-detection (Kuo / GTRI project site)', 'FICS-PCB (Trust-Hub / research publication)', 'PCB-Vision (Zenodo / arXiv)', 'CompDetect (Roboflow Universe dataset-lmrsw)'], 'notes': "Operator-authorized for RECYCLAI Phase 8C. Apache 2.0 applies to the aggregator packaging as stated on Kaggle — this does NOT prove every upstream corpus is Apache-licensed. FICS-PCB / Kuo / PCB-Vision / CompDetect retain their own access and license terms. Non-core classes (battery, LED, switch, …) collapsed to RECYCLAI 'other'. Board ids inferred from filenames; leakage across splits will BLOCK training if present. Do not claim general real-world PCB detection accuracy from this corpus alone.", 'restrictions': ['Do not redistribute the raw archive without reviewing each upstream license', 'Do not claim full legal clearance of FICS-PCB / Kuo / other upstreams', 'Keep the same board_id in only one of train/val/test', 'Attribution: cite aggregator + relevant upstream papers/sources when publishing results'], 'board_count': 718, 'image_count': 900, 'class_remap': {'source_names': ['battery', 'button', 'buzzer', 'capacitor', 'clock', 'connector', 'diode', 'display', 'fuse', 'heatsink', 'ic', 'inductor', 'led', 'pads', 'pins', 'potentiometer', 'relay', 'resistor', 'switch', 'transducer', 'transformer', 'transistor'], 'target_names': ['integrated_circuit', 'resistor', 'capacitor', 'inductor', 'connector', 'diode', 'transistor', 'other'], 'id_map': {'0': 7, '1': 7, '2': 7, '3': 2, '4': 7, '5': 4, '6': 5, '7': 7, '8': 7, '9': 7, '10': 0, '11': 3, '12': 7, '13': 7, '14': 7, '15': 7, '16': 7, '17': 1, '18': 7, '19': 7, '20': 7, '21': 6}, 'mapped': [{'source_id': 0, 'source_name': 'battery', 'target_id': 7, 'target_name': 'other'}, {'source_id': 1, 'source_name': 'button', 'target_id': 7, 'target_name': 'other'}, {'source_id': 2, 'source_name': 'buzzer', 'target_id': 7, 'target_name': 'other'}, {'source_id': 3, 'source_name': 'capacitor', 'target_id': 2, 'target_name': 'capacitor'}, {'source_id': 4, 'source_name': 'clock', 'target_id': 7, 'target_name': 'other'}, {'source_id': 5, 'source_name': 'connector', 'target_id': 4, 'target_name': 'connector'}, {'source_id': 6, 'source_name': 'diode', 'target_id': 5, 'target_name': 'diode'}, {'source_id': 7, 'source_name': 'display', 'target_id': 7, 'target_name': 'other'}, {'source_id': 8, 'source_name': 'fuse', 'target_id': 7, 'target_name': 'other'}, {'source_id': 9, 'source_name': 'heatsink', 'target_id': 7, 'target_name': 'other'}, {'source_id': 10, 'source_name': 'ic', 'target_id': 0, 'target_name': 'integrated_circuit'}, {'source_id': 11, 'source_name': 'inductor', 'target_id': 3, 'target_name': 'inductor'}, {'source_id': 12, 'source_name': 'led', 'target_id': 7, 'target_name': 'other'}, {'source_id': 13, 'source_name': 'pads', 'target_id': 7, 'target_name': 'other'}, {'source_id': 14, 'source_name': 'pins', 'target_id': 7, 'target_name': 'other'}, {'source_id': 15, 'source_name': 'potentiometer', 'target_id': 7, 'target_name': 'other'}, {'source_id': 16, 'source_name': 'relay', 'target_id': 7, 'target_name': 'other'}, {'source_id': 17, 'source_name': 'resistor', 'target_id': 1, 'target_name': 'resistor'}, {'source_id': 18, 'source_name': 'switch', 'target_id': 7, 'target_name': 'other'}, {'source_id': 19, 'source_name': 'transducer', 'target_id': 7, 'target_name': 'other'}, {'source_id': 20, 'source_name': 'transformer', 'target_id': 7, 'target_name': 'other'}, {'source_id': 21, 'source_name': 'transistor', 'target_id': 6, 'target_name': 'transistor'}]}, 'recyclai_class_names': ['integrated_circuit', 'resistor', 'capacitor', 'inductor', 'connector', 'diode', 'transistor', 'other'], 'acquisition_date': '2026-12-19'}}
- [PASS] `board_metadata` — {'mapped_stems': 900}
- [PASS] `board_split_no_leakage` — {'checked': True, 'boards_mapped': 718, 'leakage': [], 'valid': True, 'note': 'Same physical board must not appear in more than one split.'}
- [PASS] `annotation_integrity` — {'valid': True, 'box_count': 29629, 'issues': [], 'fabricated_annotations': False, 'note': 'Integrity check only — does not create labels.'}
- [PASS] `duplicate_image_groups` — {'value': 0, 'max': 0}
- [PASS] `train_and_test_nonempty` — {'train_images': 714, 'test_images': 91}
