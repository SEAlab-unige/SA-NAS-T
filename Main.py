import numpy as np
import Library_NAS

# This scripts executes a neural architecture search procedure using the library_NAS class.
# In the example, a search without energy constraint is performed on a dummy set of data ("EXAMPLE")

NO = Library_NAS.NAS(check_hw=False, life_hours_thr=np.inf,
                 n_generations=1000, n_child=5, n_mutations=1,
                 smart_start=True, is_random_walk=False,
                 nas_saver_name="Example_logger",
                 n_epochs=2, batch_size=32, multistart=2,
                 seed=42, dataset="EXAMPLE", sensor_index=0,
                 coeff=50,
                 time_l=20, time_h=60,
                 freq_l=150, freq_h=1024,
                 num_output=2)

NO.run_NAS()