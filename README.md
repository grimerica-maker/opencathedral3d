# OpenCathedral3D

A library of openly licensed 3D cathedral models, and a registry of the world's cathedrals, built only from existing digital material.

## What's here

| Folder | What it does |
|---|---|
| `db/schema.sql` | PostgreSQL and PostGIS schema: registry, candidates, assets, content-addressed files, job queue |
| `pipeline/oc3d/rights.py` | Decides whether something may be published. The default answer is no |
| `pipeline/oc3d/connectors` | Sketchfab, Zenodo, Wikimedia Commons, Internet Archive, GitHub, DataCite (Open Heritage 3D and CyArk), Europeana, OpenTopography |
| `pipeline/oc3d/discover.py` | Searches the sources, matches finds to cathedrals, keeps the backlog |
| `pipeline/mesh/optimize.mjs` | Repair, recentring and three levels of detail |
| `pipeline/oc3d/convert.py` | FBX, OBJ, USDZ, glTF, STL, PLY and Blender files through Blender; LAS, LAZ and E57 for point clouds |
| `pipeline/oc3d/verify.py` | Re-opens every export and checks its size and triangle count |
| `catalog/assets.json` | The published models, with method, extent and licence evidence |
| `web/` | Next.js site and public API. Reads the JSON snapshot in `web/data`, so it needs no database |

## Run it

```sh
docker compose up -d
export DATABASE_URL=postgresql://oc3d:oc3d@localhost:5433/opencathedral3d
cd pipeline && pip install -r requirements.txt && (cd mesh && npm install)
python -m oc3d.registry ../catalog/cathedral-registry-wikidata.json
python -m oc3d.discover                 # or name sources: discover zenodo commons
python -m oc3d.queue enqueue-assets     # needs the original files in ../originals
python -m oc3d.queue work --drain       # run several of these to go faster
python -m oc3d.verify && python -m oc3d.snapshot
cd ../web && npm install && npm run build && npm start
```

Tests: `cd pipeline && OC3D_SITE=http://localhost:3000 python -m pytest`

## Settings

| Variable | Use |
|---|---|
| `DATABASE_URL` | PostgreSQL connection |
| `OC3D_S3_BUCKET`, `OC3D_S3_ENDPOINT` | Store files in an S3-compatible bucket instead of `data/blobs` |
| `OC3D_BLOBS` | Where the site looks for local files before trying GitHub |
| `EUROPEANA_API_KEY` | Free key from Europeana. That source is skipped without it |

## Where the files are

The [`files` branch](https://github.com/grimerica-maker/opencathedral3d/tree/files) has one folder per model: the light web versions, a full GLB where it is under 95 MB, LAZ for point clouds and a `CREDIT.txt`. `web/data/release.json` says where it is and which formats are hosted, and the site only offers those. The site build copies the web versions into `web/public/m` and checks each one against its SHA-256. `python -m oc3d.publish` writes the branch.

The pipeline also makes glTF, FBX, OBJ, USDZ, STL, PLY, Blender, LAS and E57. They total about 16 GB with the originals, so they aren't hosted yet.

Each model keeps its creator's licence, shown on its page and in its folder. Reuse needs the credit line given there.

## Publishing rules

1. The licence is read on the creator's own page. If a repository also holds a copy, both must agree.
2. Geometry copied from Google Earth or another map service is rejected, whatever licence the uploader chose.
3. Models built from other people's video or photos wait for a person to check permission.
4. "Complete scan" needs a laser scan of the inside and outside at real size. Calicut is the first.
5. Scale is marked unverified unless it comes from a scanner, and is never described as independently checked.

## Known limits

- The registry follows Wikidata's "cathedral" class. Two model entries aren't in Wikidata yet, and 68 cathedrals have no coordinates.
- Name matching for archive items can pick the wrong building. Those links are labelled as unconfirmed.
- Discovery has run live for the Internet Archive and GitHub. The other connectors follow each service's API but haven't run from this code yet.
- Rebuilding cathedrals from photographs, Gaussian splats and drawings isn't built yet.
