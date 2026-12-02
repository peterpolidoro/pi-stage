;; Guix environment for the tools in this repository:
;;   guix shell -m manifest.scm -- python3 tools/gcs_usb.py
(specifications->manifest
 '("python"
   "python-pyusb"))
