import numpy as np
import scipy.io
import os
import pickle
import torch
from torch.utils.data import Dataset, DataLoader
import tqdm
import math

# A template class loading a dummy dataset for demonstration purposes.
# The function loads the data stored on the disk with the largest time window and sampling frequency
# The function performs subsampling, truncation, and reshape each input datum to make it compliant
# with the selected sampling setup.
class DiskDatasetFromIndex_FullParams(Dataset):
    def __init__(self, data_dir, fold_indices, sensor_index, coeff, time, freq, dataset_name):
        self.data_dir = data_dir
        self.sensor_index = sensor_index

        # Original sampling configuration of the data stored on the disk
        original_freq = {"EXAMPLE": 1024, "Z24": 50, "KW51": 250, "CWRU": 12000, "AIRBUS": 1024}[dataset_name]
        original_samples = np.load(os.path.join(data_dir, "X_0000000.npy"), mmap_mode="r").shape[-1]
        if dataset_name == "CWRU":
            time = time / 1000

        original_time = original_samples / original_freq
        self.num_samples_orig_time = math.floor(original_samples * freq / original_freq)

        num_samples_ideal = math.floor(self.num_samples_orig_time * time / original_time)

        self.coeff = coeff
        self.tw = math.floor(num_samples_ideal / self.coeff)
        self.num_samples = self.coeff * self.tw

        data_files = []
        labels_files = []
        print("Loading dataset on GPU")
        for f in tqdm.tqdm(os.listdir(data_dir)):
            file_path = os.path.join(data_dir, f)
            for ix in fold_indices:
                if "X_"+str(ix).zfill(7) in file_path:
                    if os.path.isfile(file_path):
                        tmp = np.transpose(np.load(file_path))
                        tmp = tmp[:, sensor_index]
                        tmp_new_freq = scipy.signal.resample(tmp, self.num_samples_orig_time)
                        tmp_new = tmp_new_freq[:self.num_samples]

                        tmp_resh = np.reshape(tmp_new, [1, self.tw, self.coeff])
                        tmp_resh = np.swapaxes(tmp_resh, 1, 2)

                        tmp_l = np.transpose(np.load(data_dir+"/Y"+f[1::]))
                        if dataset_name != "CWRU":
                            tmp_l = (tmp_l + 1) / 2

                        data_files.append(torch.Tensor(tmp_resh).float())
                        labels_files.append(torch.Tensor(tmp_l).float())

        self.data_files = data_files
        self.labels_files = labels_files

    def __len__(self):
        return len(self.data_files)

    def __getitem__(self, idx):

        sample =self.data_files[idx]
        label = self.labels_files[idx]
        return sample, label

# Copy of the dataset class were only the first training datum is loaded.
# The class allows debugging and fast calculations
class DiskDatasetOneDatum(Dataset):
    def __init__(self, data_dir, sensor_index, coeff, time, freq, dataset_name="EXAMPLE"):
        self.data_dir = data_dir
        self.sensor_index = sensor_index

        original_freq = {"EXAMPLE": 1024, "Z24": 50, "KW51": 250, "CWRU": 12000, "AIRBUS": 1024}[dataset_name]
        original_samples = np.load(os.path.join(data_dir, "X_0000000.npy"), mmap_mode="r").shape[-1]
        if dataset_name == "CWRU":
            time = time / 1000

        original_time = original_samples / original_freq
        self.num_samples_orig_time = math.floor(original_samples * freq / original_freq)

        num_samples_ideal = math.floor(self.num_samples_orig_time * time / original_time)

        self.coeff = coeff
        self.tw = math.floor(num_samples_ideal / self.coeff)
        self.num_samples = self.coeff * self.tw

        data_files = []
        labels_files = []
        f ='X_0000000.npy'
        file_path = os.path.join(data_dir, f)
        tmp = np.transpose(np.load(file_path))
        tmp = tmp[:, sensor_index]
        tmp_new_freq = scipy.signal.resample(tmp, self.num_samples_orig_time)
        tmp_new = tmp_new_freq[:self.num_samples]

        tmp_resh = np.reshape(tmp_new, [1, self.tw, self.coeff])
        tmp_resh = np.swapaxes(tmp_resh, 1, 2)

        tmp_l = np.transpose(np.load(data_dir + "/Y" + f[1::]))
        if dataset_name != "CWRU":
            tmp_l = (tmp_l + 1) / 2

        data_files.append(torch.Tensor(tmp_resh).float())
        labels_files.append(torch.Tensor(tmp_l).float())

        self.data_files = data_files
        self.labels_files = labels_files

    def __len__(self):
        return len(self.data_files)

    def __getitem__(self, idx):

        sample =self.data_files[idx]
        label = self.labels_files[idx]
        return sample, label


def load_fold_indices(i_fold, dataset="EXAMPLE"):

    with open("./Datasets/" + dataset + "/fold_train_ind.pkl", "rb") as file:
        fold_train_ind = pickle.load(file)

    with open("./Datasets/" + dataset + "/fold_test_ind.pkl", "rb") as file:
        fold_test_ind = pickle.load(file)

    fold_train_full = fold_train_ind[i_fold]
    np.random.shuffle(fold_train_full, )

    split_point = int(len(fold_train_full) * 0.8)
    fold_train = fold_train_full[:split_point]
    fold_val = fold_train_full[split_point:]
    fold_test = fold_test_ind[i_fold]

    return fold_train, fold_val, fold_test