Visual meshes and body tree of the AgiBot X1 humanoid, from
https://github.com/AgibotTech/agibot_x1_train (`resources/robots/x1`), whose
package metadata and source headers declare BSD-3-Clause (notice in LICENSE).

Changed for this film: meshes reduced from about 750,000 to 110,000 triangles
and the MJCF body tree rewritten as `x1.json`, both by `tools/x1_convert.py`.

AgiBot documents that X1's main controller reaches its limb controllers over
EtherCAT at up to 1 kHz:
https://github.com/AgibotTech/agibot_x1_infer/blob/main/doc/dcu_driver_module/dcu_driver_module.md
