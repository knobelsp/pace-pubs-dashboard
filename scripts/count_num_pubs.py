from pacepubs.bibtex_io import load_bib
print("# of publications in pace_publications.bib:", len(load_bib("data/pace_publications.bib")))