# Corrected project delivery

The full real-data pipeline completed all 10 mandatory stages. **84 tests passed.** Genuine OSM network, access, entrance, obstacle and restriction inputs now support the existing population, heat, land and suitability modules.

The provisional analysis retains **4,571 physically screened fragments**, ranks **4,030** with sufficient observed heat, and selects **10 preliminary sites** adding **82,216.62 modelled unique beneficiaries**. All ten legal-availability statuses remain unverified. Strict mapping evidence is sparse and is reported separately.

No computational candidate-count cap, invented population, fake temperatures or synthetic research sites are used. The observed satellite raster was validated and reused. Full measured runtime was **761.442 seconds**, with cumulative peak process RSS **2052.39 MB**; the final equivalent optimizer fix separately reproduced all selected IDs/benefits in **0.755 seconds**.

See [the complete execution report](EXECUTION_REPORT.md), [actual stage JSON](../output/reports/run_report.json), [selected-site CSV](../output/tables/selected_sites.csv), [top-ten map](../output/maps/top10_candidate_locations.png), and [limitations](LIMITATIONS.md). The included cached inputs support offline reproduction; the very large regional PBF and obsolete GraphML are excluded.
