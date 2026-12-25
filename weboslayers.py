# Copyright (c) 2008-2024 LG Electronics, Inc.
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
# http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
#
# This implementation introduces next generation build environment for
# Open webOS. The change introduces a mechanism to add additional layers to the
# base ones: oe-core, meta-oe, and meta-webos, and to specify the commits to be
# used for each. mcf now expects the layers to be defined in this file
# (weboslayers.py in the same directory as mcf) as a list of Python data tuples:
#
# webos_layers = [
# ('layer-name', priority, 'URL', 'submission', 'working-dir'),
# ...
# ]
#
# where:
#
# layer-name  = Unique identifier; it represents the layer directory containing
#               conf/layer.conf.
#
# priority    = Integer layer priority as defined by OpenEmbedded. It also
#               specifies the order in which layers are searched for files.
#               Larger values have higher priority. A value of -1 indicates
#               that the entry is not a layer; for example, bitbake.
#
# URL         = The Git repository address for the layer from which to clone.
#               A value of '' skips the cloning.
#
# submission  = The information used by Git to checkout and identify the precise
#               content. Submission values could be "branch=<name>" and
#               "commit=<id>" or "tag=<tag>". Omitted branch information means
#               only that "master" will be used as the name of the local
#               branch. Omitted commit or tag means origin/HEAD will be checked
#               out (which might NOT be origin/master, although
#               it usually is).
#
# working-dir = Alternative directory for the layer.
#
# The name of the distribution is also defined in this file
# along with a list of the valid MACHINE-s
#

import os
import runpy

Distribution = "webos"

# Supported MACHINE-s
Machines = ['qemux86', 'qemux86-64', 'qemuarm', 'raspberrypi3', 'raspberrypi3-64', 'raspberrypi4', 'raspberrypi4-64', 'raspberrypi5', 'intel-corei7-64', 'wsl2']

# github.com/openembedded repositories are read-only mirrors of the authoritative
# repositories on git.openembedded.org
webos_layers = [
('bitbake',                   -1, 'https://github.com/openembedded/bitbake.git',            'branch=2.18,commit=6e260eb6ab1', ''),

('meta',                       5, 'https://github.com/openembedded/openembedded-core.git',  'branch=wrynose,commit=1dc4b90903b', 'oe-core'),

('meta-oe',                   10, 'https://github.com/openembedded/meta-openembedded.git',  'branch=wrynose,commit=e720cf76b3', 'meta-oe'),
('meta-multimedia',           11, 'https://github.com/openembedded/meta-openembedded.git',  '', 'meta-oe'),
('meta-networking',           12, 'https://github.com/openembedded/meta-openembedded.git',  '', 'meta-oe'),
('meta-python',               13, 'https://github.com/openembedded/meta-openembedded.git',  '', 'meta-oe'),
('meta-filesystems',          14, 'https://github.com/openembedded/meta-openembedded.git',  '', 'meta-oe'),

('meta-clang',                15, 'https://github.com/kraj/meta-clang.git',                 'branch=wrynose,commit=ef0d22f21910', ''),
('meta-virtualization',       16, 'https://git.yoctoproject.org/git/meta-virtualization',   'branch=wrynose,commit=964b5c0f2bc', ''),

('meta-qt6',                  20, 'https://code.qt.io/yocto/meta-qt6.git',                  'branch=6.8,commit=7debcef4c81', ''),

('meta-webos',                40, 'https://github.com/tuxasdeveloper/meta-webosose.git',     'branch=wrynose,commit=3b679b10', ''),

('meta-raspberrypi',          50, 'https://github.com/agherzan/meta-raspberrypi.git',       'branch=wrynose,commit=39feb5cd54a', ''),
('meta-webos-raspberrypi',    51, 'https://github.com/tuxasdeveloper/meta-webosose.git',          '', ''),
('meta-wsl2',                 50, 'https://github.com/tuxasdeveloper/meta-wsl2.git',        'branch=wrynose,commit=610feaeb', ''),
('meta-webos-wsl2',           52, 'https://github.com/tuxasdeveloper/meta-webosose.git',          '', ''),
('meta-flutter',              12, 'https://github.com/meta-flutter/meta-flutter.git',     'branch=wrynose,commit=4046ec4d5f1f', ''),
('meta-webos-flutter',        55, 'https://github.com/tuxasdeveloper/meta-webosose.git',          '', ''),
('meta-webos-virtualization', 53, 'https://github.com/tuxasdeveloper/meta-webosose.git',          '', ''),
('meta-intel',          54, 'https://git.yoctoproject.org/meta-intel',       'branch=wrynose,commit=fcd2544222a', ''),

('meta-security',             76, 'https://git.yoctoproject.org/git/meta-security',         'branch=wrynose,commit=3b3a25cf5d2', ''),
]

# Extra layers for this checkout only. weboslayers-local.py, next to this file
# and not in Git, is read when it exists. It defines webos_layers in the same
# format, and its entries are added to the list above.
_local_layers = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'weboslayers-local.py')
if os.path.isfile(_local_layers):
    webos_layers += runpy.run_path(_local_layers)['webos_layers']
