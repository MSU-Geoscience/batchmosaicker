import os
import time
from uas_utils import mosaic_by_date

start = time.time()
PATH = '/mnt/13aa104a-192c-43e5-95af-68aba6ac57a9/Micasense_Updated_Imagery/2018-05_No_Vignette/2018-05-11'
groups = mosaic_by_date(PATH)

end = time.time()
print 'The code took ',((end - start)* 0.0166667), ' minutes to run'
