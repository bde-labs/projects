import unittest

from image_label_scan.cli import check_text
from image_label_scan.load import InputError


class ScanTests(unittest.TestCase):

    def test_scan_inspect_array_clean(self) -> None:
        self.assertEqual(check_text('[{"Config": {"Labels": {"org.opencontainers.image.source": "https://example.invalid/demo"}}}]'), ('shape: inspect-array\nsummary: 0 findings\n', 0))

    def test_scan_inspect_array_null_labels_and_annotations(self) -> None:
        self.assertEqual(check_text('[{"Config": {"Labels": null}, "Annotations": null}]'), ('shape: inspect-array\nsummary: 0 findings\n', 0))

    def test_scan_inspect_array_config_without_labels(self) -> None:
        self.assertEqual(check_text('[{"Config": {}}]'), ('shape: inspect-array\nsummary: 0 findings\n', 0))

    def test_scan_inspect_array_second_image_flagged(self) -> None:
        self.assertEqual(check_text('[{"Config": {"Labels": {"org.opencontainers.image.source": "https://example.invalid/demo"}}}, {"Config": {"Labels": {"io.containers.autoupdate": "registry"}}}]'), ('shape: inspect-array\n[1].Config.Labels: autoupdate-label: key io.containers.autoupdate (value registry)\nsummary: 1 findings\n', 1))

    def test_scan_oci_config_clean(self) -> None:
        self.assertEqual(check_text('{"config": {"Labels": {"org.opencontainers.image.source": "https://example.invalid/demo"}}}'), ('shape: oci-config\nsummary: 0 findings\n', 0))

    def test_scan_oci_config_without_labels(self) -> None:
        self.assertEqual(check_text('{"config": {}}'), ('shape: oci-config\nsummary: 0 findings\n', 0))

    def test_scan_oci_manifest_clean(self) -> None:
        self.assertEqual(check_text('{"schemaVersion": 2, "layers": [{"annotations": {"e": "f"}}], "annotations": {"a": "b"}, "config": {"annotations": {"c": "d"}}}'), ('shape: oci-manifest\nsummary: 0 findings\n', 0))

    def test_scan_oci_manifest_no_layers(self) -> None:
        self.assertEqual(check_text('{"layers": []}'), ('shape: oci-manifest\nsummary: 0 findings\n', 0))

    def test_scan_oci_manifest_null_config(self) -> None:
        self.assertEqual(check_text('{"layers": [], "config": null}'), ('shape: oci-manifest\nsummary: 0 findings\n', 0))

    def test_scan_oci_index_clean(self) -> None:
        self.assertEqual(check_text('{"manifests": [{"annotations": {"c": "d"}}], "annotations": {"a": "b"}}'), ('shape: oci-index\nsummary: 0 findings\n', 0))

    def test_scan_oci_index_no_manifests(self) -> None:
        self.assertEqual(check_text('{"manifests": []}'), ('shape: oci-index\nsummary: 0 findings\n', 0))

    def test_scan_invalid_json(self) -> None:
        with self.assertRaises(InputError) as caught:
            check_text('{')
        self.assertEqual(str(caught.exception), 'unrecognized-input: invalid JSON')

    def test_scan_json_nan_constant(self) -> None:
        with self.assertRaises(InputError) as caught:
            check_text('[NaN]')
        self.assertEqual(str(caught.exception), 'unrecognized-input: invalid JSON')

    def test_scan_json_nesting_too_deep(self) -> None:
        with self.assertRaises(InputError) as caught:
            check_text('[' * 100000)
        self.assertEqual(str(caught.exception), 'unrecognized-input: invalid JSON')

    def test_scan_duplicate_key_in_labels(self) -> None:
        with self.assertRaises(InputError) as caught:
            check_text('{"config": {"Labels": {"a": "b", "a": "c"}}}')
        self.assertEqual(str(caught.exception), 'unrecognized-input: duplicate key')

    def test_scan_duplicate_top_level_key(self) -> None:
        with self.assertRaises(InputError) as caught:
            check_text('{"layers": [], "layers": []}')
        self.assertEqual(str(caught.exception), 'unrecognized-input: duplicate key')

    def test_scan_scalar_number(self) -> None:
        with self.assertRaises(InputError) as caught:
            check_text('1')
        self.assertEqual(str(caught.exception), 'unrecognized-input: unknown shape')

    def test_scan_scalar_string(self) -> None:
        with self.assertRaises(InputError) as caught:
            check_text('"x"')
        self.assertEqual(str(caught.exception), 'unrecognized-input: unknown shape')

    def test_scan_scalar_null(self) -> None:
        with self.assertRaises(InputError) as caught:
            check_text('null')
        self.assertEqual(str(caught.exception), 'unrecognized-input: unknown shape')

    def test_scan_empty_array(self) -> None:
        with self.assertRaises(InputError) as caught:
            check_text('[]')
        self.assertEqual(str(caught.exception), 'unrecognized-input: unknown shape')

    def test_scan_empty_object(self) -> None:
        with self.assertRaises(InputError) as caught:
            check_text('{}')
        self.assertEqual(str(caught.exception), 'unrecognized-input: unknown shape')

    def test_scan_array_of_numbers(self) -> None:
        with self.assertRaises(InputError) as caught:
            check_text('[1]')
        self.assertEqual(str(caught.exception), 'unrecognized-input: unknown shape')

    def test_scan_array_item_without_config(self) -> None:
        with self.assertRaises(InputError) as caught:
            check_text('[{"Labels": {}}]')
        self.assertEqual(str(caught.exception), 'unrecognized-input: unknown shape')

    def test_scan_array_item_config_not_object(self) -> None:
        with self.assertRaises(InputError) as caught:
            check_text('[{"Config": []}]')
        self.assertEqual(str(caught.exception), 'unrecognized-input: unknown shape')

    def test_scan_array_second_item_not_inspect(self) -> None:
        with self.assertRaises(InputError) as caught:
            check_text('[{"Config": {}}, {}]')
        self.assertEqual(str(caught.exception), 'unrecognized-input: unknown shape')

    def test_scan_manifests_and_layers_together(self) -> None:
        with self.assertRaises(InputError) as caught:
            check_text('{"manifests": [], "layers": []}')
        self.assertEqual(str(caught.exception), 'unrecognized-input: unknown shape')

    def test_scan_config_null_alone(self) -> None:
        with self.assertRaises(InputError) as caught:
            check_text('{"config": null}')
        self.assertEqual(str(caught.exception), 'unrecognized-input: unknown shape')

    def test_scan_unrelated_object(self) -> None:
        with self.assertRaises(InputError) as caught:
            check_text('{"name": "x"}')
        self.assertEqual(str(caught.exception), 'unrecognized-input: unknown shape')

    def test_scan_config_not_object(self) -> None:
        with self.assertRaises(InputError) as caught:
            check_text('{"config": "x"}')
        self.assertEqual(str(caught.exception), 'unrecognized-input: not an object at config')

    def test_scan_manifest_config_not_object(self) -> None:
        with self.assertRaises(InputError) as caught:
            check_text('{"layers": [], "config": 1}')
        self.assertEqual(str(caught.exception), 'unrecognized-input: not an object at config')

    def test_scan_layers_not_list(self) -> None:
        with self.assertRaises(InputError) as caught:
            check_text('{"layers": {}}')
        self.assertEqual(str(caught.exception), 'unrecognized-input: not a list at layers')

    def test_scan_layer_not_object(self) -> None:
        with self.assertRaises(InputError) as caught:
            check_text('{"layers": [1]}')
        self.assertEqual(str(caught.exception), 'unrecognized-input: not an object at layers')

    def test_scan_manifests_not_list(self) -> None:
        with self.assertRaises(InputError) as caught:
            check_text('{"manifests": "x"}')
        self.assertEqual(str(caught.exception), 'unrecognized-input: not a list at manifests')

    def test_scan_manifest_entry_not_object(self) -> None:
        with self.assertRaises(InputError) as caught:
            check_text('{"manifests": [[]]}')
        self.assertEqual(str(caught.exception), 'unrecognized-input: not an object at manifests')

    def test_scan_labels_not_object(self) -> None:
        with self.assertRaises(InputError) as caught:
            check_text('{"config": {"Labels": []}}')
        self.assertEqual(str(caught.exception), 'unrecognized-input: not an object at config.Labels')

    def test_scan_label_value_not_string(self) -> None:
        with self.assertRaises(InputError) as caught:
            check_text('{"config": {"Labels": {"a": 1}}}')
        self.assertEqual(str(caught.exception), 'unrecognized-input: non-string value at config.Labels')

    def test_scan_annotation_value_null(self) -> None:
        with self.assertRaises(InputError) as caught:
            check_text('{"layers": [], "annotations": {"a": null}}')
        self.assertEqual(str(caught.exception), 'unrecognized-input: non-string value at annotations')

    def test_scan_layer_annotations_not_object(self) -> None:
        with self.assertRaises(InputError) as caught:
            check_text('{"layers": [{}, {"annotations": "x"}]}')
        self.assertEqual(str(caught.exception), 'unrecognized-input: not an object at layers[1].annotations')

    def test_scan_inspect_annotations_not_object(self) -> None:
        with self.assertRaises(InputError) as caught:
            check_text('[{"Config": {}, "Annotations": 1}]')
        self.assertEqual(str(caught.exception), 'unrecognized-input: not an object at [0].Annotations')

    def test_scan_inspect_labels_not_object(self) -> None:
        with self.assertRaises(InputError) as caught:
            check_text('[{"Config": {"Labels": "x"}}]')
        self.assertEqual(str(caught.exception), 'unrecognized-input: not an object at [0].Config.Labels')

    def test_scan_checkpoint_in_inspect_annotations(self) -> None:
        self.assertEqual(check_text('[{"Config": {"Labels": {"org.opencontainers.image.source": "https://example.invalid/demo"}}, "Annotations": {"io.podman.annotations.checkpoint.runtime.name": "crun"}}]'), ('shape: inspect-array\n[0].Annotations: checkpoint-annotation: key io.podman.annotations.checkpoint.runtime.name (value crun)\nsummary: 1 findings\n', 1))

    def test_scan_checkpoint_in_inspect_labels(self) -> None:
        self.assertEqual(check_text('[{"Config": {"Labels": {"io.podman.annotations.checkpoint.runtime.name": "x"}}}]'), ('shape: inspect-array\n[0].Config.Labels: checkpoint-annotation: key io.podman.annotations.checkpoint.runtime.name (value x)\nsummary: 1 findings\n', 1))

    def test_scan_checkpoint_in_oci_config_labels(self) -> None:
        self.assertEqual(check_text('{"config": {"Labels": {"io.podman.annotations.checkpoint.runtime.name": ""}}}'), ('shape: oci-config\nconfig.Labels: checkpoint-annotation: key io.podman.annotations.checkpoint.runtime.name (value )\nsummary: 1 findings\n', 1))

    def test_scan_checkpoint_in_manifest_annotations(self) -> None:
        self.assertEqual(check_text('{"schemaVersion": 2, "layers": [], "annotations": {"io.podman.annotations.checkpoint.runtime.name": "runc"}}'), ('shape: oci-manifest\nannotations: checkpoint-annotation: key io.podman.annotations.checkpoint.runtime.name (value runc)\nsummary: 1 findings\n', 1))

    def test_scan_checkpoint_in_manifest_config_annotations(self) -> None:
        self.assertEqual(check_text('{"schemaVersion": 2, "layers": [], "config": {"annotations": {"io.podman.annotations.checkpoint.runtime.name": "runc"}}}'), ('shape: oci-manifest\nconfig.annotations: checkpoint-annotation: key io.podman.annotations.checkpoint.runtime.name (value runc)\nsummary: 1 findings\n', 1))

    def test_scan_checkpoint_in_layer_annotations(self) -> None:
        self.assertEqual(check_text('{"schemaVersion": 2, "layers": [{"annotations": {}}, {"annotations": {"io.podman.annotations.checkpoint.runtime.name": "runc"}}]}'), ('shape: oci-manifest\nlayers[1].annotations: checkpoint-annotation: key io.podman.annotations.checkpoint.runtime.name (value runc)\nsummary: 1 findings\n', 1))

    def test_scan_checkpoint_in_index_annotations(self) -> None:
        self.assertEqual(check_text('{"manifests": [], "annotations": {"io.podman.annotations.checkpoint.runtime.name": "runc"}}'), ('shape: oci-index\nannotations: checkpoint-annotation: key io.podman.annotations.checkpoint.runtime.name (value runc)\nsummary: 1 findings\n', 1))

    def test_scan_checkpoint_in_index_manifest_entry(self) -> None:
        self.assertEqual(check_text('{"manifests": [{"annotations": {}}, {"annotations": {"io.podman.annotations.checkpoint.runtime.name": "runc"}}]}'), ('shape: oci-index\nmanifests[1].annotations: checkpoint-annotation: key io.podman.annotations.checkpoint.runtime.name (value runc)\nsummary: 1 findings\n', 1))

    def test_scan_checkpoint_similar_keys_not_reported(self) -> None:
        self.assertEqual(check_text('{"config": {"Labels": {"io.podman.annotations.checkpoint.runtime.names": "x", "IO.PODMAN.ANNOTATIONS.CHECKPOINT.RUNTIME.NAME": "x", "io.podman.annotations.checkpoint.runtime": "x"}}}'), ('shape: oci-config\nsummary: 0 findings\n', 0))

    def test_scan_checkpoint_value_with_control_and_non_ascii(self) -> None:
        self.assertEqual(check_text('{"config": {"Labels": {"io.podman.annotations.checkpoint.runtime.name": "a\\u00e9\\tb"}}}'), ('shape: oci-config\nconfig.Labels: checkpoint-annotation: key io.podman.annotations.checkpoint.runtime.name (value a??b)\nsummary: 1 findings\n', 1))

    def test_scan_autoupdate_label(self) -> None:
        self.assertEqual(check_text('{"config": {"Labels": {"io.containers.autoupdate": "registry"}}}'), ('shape: oci-config\nconfig.Labels: autoupdate-label: key io.containers.autoupdate (value registry)\nsummary: 1 findings\n', 1))

    def test_scan_autoupdate_authfile_label(self) -> None:
        self.assertEqual(check_text('{"config": {"Labels": {"io.containers.autoupdate.authfile": "/etc/x"}}}'), ('shape: oci-config\nconfig.Labels: autoupdate-label: key io.containers.autoupdate.authfile (value /etc/x)\nsummary: 1 findings\n', 1))

    def test_scan_systemd_unit_label(self) -> None:
        self.assertEqual(check_text('{"config": {"Labels": {"PODMAN_SYSTEMD_UNIT": "evil.service"}}}'), ('shape: oci-config\nconfig.Labels: autoupdate-label: key PODMAN_SYSTEMD_UNIT (value evil.service)\nsummary: 1 findings\n', 1))

    def test_scan_autoupdate_in_manifest_annotations(self) -> None:
        self.assertEqual(check_text('{"schemaVersion": 2, "layers": [], "annotations": {"PODMAN_SYSTEMD_UNIT": "u"}}'), ('shape: oci-manifest\nannotations: autoupdate-label: key PODMAN_SYSTEMD_UNIT (value u)\nsummary: 1 findings\n', 1))

    def test_scan_autoupdate_in_layer_annotations(self) -> None:
        self.assertEqual(check_text('{"schemaVersion": 2, "layers": [{"annotations": {"io.containers.autoupdate": "local"}}]}'), ('shape: oci-manifest\nlayers[0].annotations: autoupdate-label: key io.containers.autoupdate (value local)\nsummary: 1 findings\n', 1))

    def test_scan_autoupdate_long_value_is_cut(self) -> None:
        self.assertEqual(check_text('{"config": {"Labels": {"io.containers.autoupdate": "xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx"}}}'), ('shape: oci-config\nconfig.Labels: autoupdate-label: key io.containers.autoupdate (value xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx...)\nsummary: 1 findings\n', 1))

    def test_scan_autoupdate_40_char_value_is_not_cut(self) -> None:
        self.assertEqual(check_text('{"config": {"Labels": {"io.containers.autoupdate": "xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx"}}}'), ('shape: oci-config\nconfig.Labels: autoupdate-label: key io.containers.autoupdate (value xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx)\nsummary: 1 findings\n', 1))

    def test_scan_autoupdate_similar_keys_not_reported(self) -> None:
        self.assertEqual(check_text('{"config": {"Labels": {"io.containers.autoupdate.x": "1", "podman_systemd_unit": "1", "io.containers.autoupdate ": "1"}}}'), ('shape: oci-config\nsummary: 0 findings\n', 0))

    def test_scan_compose_file_empty(self) -> None:
        self.assertEqual(check_text('{"schemaVersion": 2, "layers": [], "annotations": {"com.docker.compose.file": ""}}'), ('shape: oci-manifest\nannotations: compose-file-annotation: key com.docker.compose.file (value )\nsummary: 1 findings\n', 1))

    def test_scan_compose_file_dot(self) -> None:
        self.assertEqual(check_text('{"schemaVersion": 2, "layers": [], "annotations": {"com.docker.compose.file": "."}}'), ('shape: oci-manifest\nannotations: compose-file-annotation: key com.docker.compose.file (value .)\nsummary: 1 findings\n', 1))

    def test_scan_compose_file_dotdot(self) -> None:
        self.assertEqual(check_text('{"schemaVersion": 2, "layers": [], "annotations": {"com.docker.compose.file": ".."}}'), ('shape: oci-manifest\nannotations: compose-file-annotation: key com.docker.compose.file (value ..)\nsummary: 1 findings\n', 1))

    def test_scan_compose_file_slash(self) -> None:
        self.assertEqual(check_text('{"schemaVersion": 2, "layers": [], "annotations": {"com.docker.compose.file": "a/b.yaml"}}'), ('shape: oci-manifest\nannotations: compose-file-annotation: key com.docker.compose.file (value a/b.yaml)\nsummary: 1 findings\n', 1))

    def test_scan_compose_file_absolute(self) -> None:
        self.assertEqual(check_text('{"schemaVersion": 2, "layers": [], "annotations": {"com.docker.compose.file": "/etc/passwd"}}'), ('shape: oci-manifest\nannotations: compose-file-annotation: key com.docker.compose.file (value /etc/passwd)\nsummary: 1 findings\n', 1))

    def test_scan_compose_file_backslash(self) -> None:
        self.assertEqual(check_text('{"schemaVersion": 2, "layers": [], "annotations": {"com.docker.compose.file": "a\\\\b"}}'), ('shape: oci-manifest\nannotations: compose-file-annotation: key com.docker.compose.file (value a\\b)\nsummary: 1 findings\n', 1))

    def test_scan_compose_file_nul_byte(self) -> None:
        self.assertEqual(check_text('{"schemaVersion": 2, "layers": [], "annotations": {"com.docker.compose.file": "a\\u0000b"}}'), ('shape: oci-manifest\nannotations: compose-file-annotation: key com.docker.compose.file (value a?b)\nsummary: 1 findings\n', 1))

    def test_scan_compose_envfile_slash(self) -> None:
        self.assertEqual(check_text('{"schemaVersion": 2, "layers": [], "annotations": {"com.docker.compose.envfile": "../x.env"}}'), ('shape: oci-manifest\nannotations: compose-file-annotation: key com.docker.compose.envfile (value ../x.env)\nsummary: 1 findings\n', 1))

    def test_scan_compose_envfile_empty_on_layer(self) -> None:
        self.assertEqual(check_text('{"schemaVersion": 2, "layers": [{"annotations": {"com.docker.compose.envfile": ""}}]}'), ('shape: oci-manifest\nlayers[0].annotations: compose-file-annotation: key com.docker.compose.envfile (value )\nsummary: 1 findings\n', 1))

    def test_scan_compose_file_on_config_annotations(self) -> None:
        self.assertEqual(check_text('{"schemaVersion": 2, "layers": [], "config": {"annotations": {"com.docker.compose.file": "x/y"}}}'), ('shape: oci-manifest\nconfig.annotations: compose-file-annotation: key com.docker.compose.file (value x/y)\nsummary: 1 findings\n', 1))

    def test_scan_compose_file_on_index(self) -> None:
        self.assertEqual(check_text('{"manifests": [], "annotations": {"com.docker.compose.file": "x/y"}}'), ('shape: oci-index\nannotations: compose-file-annotation: key com.docker.compose.file (value x/y)\nsummary: 1 findings\n', 1))

    def test_scan_compose_file_on_inspect_annotations(self) -> None:
        self.assertEqual(check_text('[{"Config": {"Labels": {"org.opencontainers.image.source": "https://example.invalid/demo"}}, "Annotations": {"com.docker.compose.file": ".."}}]'), ('shape: inspect-array\n[0].Annotations: compose-file-annotation: key com.docker.compose.file (value ..)\nsummary: 1 findings\n', 1))

    def test_scan_compose_plain_file_name_not_reported(self) -> None:
        self.assertEqual(check_text('{"schemaVersion": 2, "layers": [], "annotations": {"com.docker.compose.file": "compose.override.yaml", "com.docker.compose.envfile": "app.env"}}'), ('shape: oci-manifest\nsummary: 0 findings\n', 0))

    def test_scan_compose_dotted_names_not_reported(self) -> None:
        self.assertEqual(check_text('{"schemaVersion": 2, "layers": [], "annotations": {"com.docker.compose.file": "..hidden", "com.docker.compose.envfile": "a.b"}}'), ('shape: oci-manifest\nsummary: 0 findings\n', 0))

    def test_scan_compose_key_in_labels_not_reported(self) -> None:
        self.assertEqual(check_text('{"config": {"Labels": {"com.docker.compose.file": "../x"}}}'), ('shape: oci-config\nsummary: 0 findings\n', 0))

    def test_scan_compose_key_in_inspect_labels_not_reported(self) -> None:
        self.assertEqual(check_text('[{"Config": {"Labels": {"com.docker.compose.file": ""}}}]'), ('shape: inspect-array\nsummary: 0 findings\n', 0))

    def test_scan_compose_similar_key_not_reported(self) -> None:
        self.assertEqual(check_text('{"schemaVersion": 2, "layers": [], "annotations": {"com.docker.compose.files": "../x", "COM.DOCKER.COMPOSE.FILE": "../x"}}'), ('shape: oci-manifest\nsummary: 0 findings\n', 0))

    def test_scan_findings_follow_map_order_then_key_order(self) -> None:
        self.assertEqual(check_text('{"schemaVersion": 2, "layers": [{"annotations": {"io.containers.autoupdate": "r"}}, {"annotations": {"com.docker.compose.file": "/"}}], "annotations": {"PODMAN_SYSTEMD_UNIT": "u", "io.podman.annotations.checkpoint.runtime.name": "c"}, "config": {"annotations": {"com.docker.compose.envfile": ".."}}}'), ('shape: oci-manifest\nannotations: autoupdate-label: key PODMAN_SYSTEMD_UNIT (value u)\nannotations: checkpoint-annotation: key io.podman.annotations.checkpoint.runtime.name (value c)\nconfig.annotations: compose-file-annotation: key com.docker.compose.envfile (value ..)\nlayers[0].annotations: autoupdate-label: key io.containers.autoupdate (value r)\nlayers[1].annotations: compose-file-annotation: key com.docker.compose.file (value /)\nsummary: 5 findings\n', 1))

    def test_scan_same_key_in_two_maps_is_reported_twice(self) -> None:
        self.assertEqual(check_text('[{"Config": {"Labels": {"io.containers.autoupdate": "a"}}, "Annotations": {"io.containers.autoupdate": "b"}}]'), ('shape: inspect-array\n[0].Config.Labels: autoupdate-label: key io.containers.autoupdate (value a)\n[0].Annotations: autoupdate-label: key io.containers.autoupdate (value b)\nsummary: 2 findings\n', 1))

    def test_scan_two_inspect_images_in_order(self) -> None:
        self.assertEqual(check_text('[{"Config": {"Labels": {"PODMAN_SYSTEMD_UNIT": "u"}}}, {"Config": {"Labels": {"io.containers.autoupdate": "a"}}}]'), ('shape: inspect-array\n[0].Config.Labels: autoupdate-label: key PODMAN_SYSTEMD_UNIT (value u)\n[1].Config.Labels: autoupdate-label: key io.containers.autoupdate (value a)\nsummary: 2 findings\n', 1))

    def test_scan_many_ordinary_labels_are_clean(self) -> None:
        self.assertEqual(check_text('{"config": {"Labels": {"org.opencontainers.image.source": "v", "org.opencontainers.image.title": "v", "org.opencontainers.image.version": "v", "org.opencontainers.image.licenses": "v"}}}'), ('shape: oci-config\nsummary: 0 findings\n', 0))
