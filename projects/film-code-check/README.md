# Film code check

Check one Sportscode-style film-tag XML file offline from this directory:

```sh
python3 -B -m film_code_check.cli samples/valid.xml
python3 -B -m film_code_check.cli - < samples/valid.xml
bash check
```

The structure comes from [kloppy's open-source documentation](https://kloppy.pysport.org/user-guide/loading-data/sportscode/) (BSD 3-Clause), not an official Hudl schema. This tool checks format only. It treats start equal to end as an error. It does not check periods. It refuses DOCTYPE and entity declarations even inside comments, and accepts only UTF-8 input. It has no video, Hudl, or kloppy integration.
