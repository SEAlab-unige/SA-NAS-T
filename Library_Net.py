from tqdm import tqdm
import copy
import numpy as np
import scipy

import torch
import torch.nn as nn
import torch.optim as optim
from fvcore.nn import FlopCountAnalysis
import torch.nn.init as init

import Library_compute_stats

# The class describing the set of admissible neural networks built using the blocks, described in the block class, that constitute the search space.
class Net:
    def __init__(self, block_list, coeff, time, freq, nas_saver_name="NAS_logger", n_epochs=100, multistart=2, patience=30, num_output=3):

        # List of blocks defining the network backbone
        self.block_list = block_list

        # Lof file name
        self.nas_saver_name = nas_saver_name

        # Sampling parameters
        self.coeff = coeff
        self.time = time
        self.freq = freq

        # Training parameters
        self.patience = patience
        self.n_epochs = n_epochs
        self.multistart = multistart

        # Workstation setup
        self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")

        # Number of labels
        self.num_output = num_output

    # Utility function for the learning rate
    def get_lr(self):
        for param_group in self.optimizer.param_groups:
            return param_group['lr']

    # Short description of the network architecture
    def short_description(self):
        with open(self.nas_saver_name + '.txt', 'a') as writer:
            writer.write('Net: len = ' + str(len(self.block_list)) + ' coeff  ' + str(self.coeff) + ' time  ' + str(self.time) + ' freq  ' + str(self.freq) + '\n')
        return True

    # Description of the network architecture
    def dump(self):
        with open(self.nas_saver_name + '.txt', 'a') as writer:
            writer.write(' NET: \n')
        self.short_description()
        for i in range(len(self.block_list)):
            self.block_list[i].dump()
        with open(self.nas_saver_name + '.txt', 'a') as writer:
            writer.write('\n')

    # This function instantiates the network layers in torch using the information stored in the class fields
    def inst_torch(self):
        layers = []

        o = self.block_list[0].inst_torch()
        layers += o

        if len(self.block_list) > 1:
            for i_blk in range(1, len(self.block_list)):
                o = self.block_list[i_blk].inst_torch()
                layers += o

        layers.append(nn.AdaptiveAvgPool2d((1, 1)))
        layers.append(nn.Flatten())
        layers.append(nn.Linear(self.block_list[len(self.block_list) - 1].n_filters, self.num_output))

        self.model = nn.Sequential(*layers).to(self.device)

        self.criterion = nn.CrossEntropyLoss()
        self.optimizer = optim.Adam(self.model.parameters(), lr=0.001)
        self.early_stopping = EarlyStopping(patience=self.patience, verbose=True)
        self.scheduler = optim.lr_scheduler.ReduceLROnPlateau(self.optimizer, mode='min', factor=0.5, patience=10)

        self.model.apply(weights_init)

        return self.model

    # Standard instance of the training loop with early stop based on the validation loss
    def training_loop(self, train_loader, val_loader):
        for epoch in range(self.n_epochs):
            step = 0
            p_train = []
            y_train = []

            self.model.train(True)
            train_loss = 0
            for batch_data, targets in tqdm(train_loader):
                batch_data = batch_data.to(self.device)
                targets = targets.to(self.device).long()

                self.optimizer.zero_grad()

                preds = self.model(batch_data)

                loss = self.criterion(input=preds, target=targets.reshape(-1),)

                loss.backward()
                self.optimizer.step()

                p_train.append(preds.cpu().detach().numpy())
                y_train.append(targets.cpu().numpy())

                step = step + 1
                train_loss += loss.item()

            p_train = np.concatenate(p_train, axis=0)
            y_train = np.concatenate(y_train, axis=0)

            ps_train = scipy.special.softmax(p_train, axis=1)

            cm_tr, accuracy_tr, prec_tr, rec_tr, f1_tr = Library_compute_stats.compute_descriptors(y_train, ps_train)
            train_loss /= len(train_loader)
            print(f'Current learning rate: {self.get_lr()}')
            print(f'Epoch [{epoch + 1}/{self.n_epochs}], Loss: {train_loss:.4f} equivalent accuracy {accuracy_tr:.6f}')

            self.model.eval()

            val_loss = 0.0
            p_val = []
            y_val = []
            with torch.no_grad():
                for batch_data, targets in val_loader:
                    targets = targets.to(self.device).long()
                    batch_data = batch_data.to(self.device)
                    outputs = self.model(batch_data)
                    p_val.append(outputs.cpu().numpy())
                    y_val.append(targets.cpu().numpy())  #

                    loss = self.criterion(input=outputs, target=targets.reshape(-1), )
                    val_loss += loss.item()

            p_val = np.concatenate(p_val, axis=0)
            y_val = np.concatenate(y_val, axis=0)
            ps_val = scipy.special.softmax(p_val, axis=1)

            cm_v, accuracy_v, prec_v, rec_v, f1_v = Library_compute_stats.compute_descriptors(y_val, ps_val)

            val_loss /= len(val_loader)
            print(f'Epoch {epoch + 1}, Validation Loss: {val_loss:.6f} equivalent accuracy {accuracy_v:.6f}')

            self.scheduler.step(val_loss)

            self.early_stopping(val_loss, self.model)
            if self.early_stopping.early_stop:
                print("Early stopping")
                break

        return self.testing_performance(val_loader)

    # Testing routine measuring confusion matrix, accuracy precision, recall, F1, and loss on the testing data
    def testing_performance(self, test_loader):

        self.model.load_state_dict(torch.load('checkpoint.pt'))
        self.model.eval()

        test_loss = 0.0
        p_test = []
        y_test = []

        with torch.no_grad():
            for batch_data, targets in test_loader:
                targets = targets.to(self.device).long()
                batch_data = batch_data.to(self.device)

                outputs = self.model(batch_data)

                p_test.append(outputs.cpu().numpy())
                y_test.append(targets.cpu().numpy())

                loss = self.criterion(input=outputs, target=targets.reshape(-1), )

                test_loss += loss.item()

        p_test = np.concatenate(p_test, axis=0)
        y_test = np.concatenate(y_test, axis=0)
        ps_test = scipy.special.softmax(p_test, axis=1)

        cm_ts, accuracy_ts, prec_ts, rec_ts, f1_ts = Library_compute_stats.compute_descriptors(y_test, ps_test)
        print(accuracy_ts)
        test_loss /= len(test_loader)

        return cm_ts, accuracy_ts, prec_ts, rec_ts, f1_ts, test_loss

    # Training routine with multi start training
    def train_routine(self, train_loader, val_loader, test_loader):
        best_val_loss = 10000
        for i_mult in range(self.multistart):
            self.inst_torch()
            cm_v, acc_v, prec_v, rec_v, f1_v, val_loss = self.training_loop(train_loader, val_loader)

            if best_val_loss > val_loss:
                cm_ts, acc_ts, prec_ts, rec_ts, f1_ts, test_loss = self.testing_performance(test_loader)
                best_val_loss = val_loss
                best_weights = copy.deepcopy(self.model.state_dict())
                best_res = cm_v, acc_v, prec_v, rec_v, f1_v, cm_ts, acc_ts, prec_ts, rec_ts, f1_ts
        self.model.load_state_dict(best_weights)
        return best_res

    # Utility function measuring the FLOPS for a single inference
    def compute_flops(self, input):
        flops = FlopCountAnalysis(self.model, input)
        self.flops = flops.total()


# An implementation of the early stopping regularization strategy for neural networks
class EarlyStopping:
    def __init__(self, patience=7, delta=0, path='checkpoint.pt', verbose=False):
        self.patience = patience
        self.delta = delta
        self.path = path
        self.verbose = verbose
        self.counter = 0
        self.best_score = None
        self.early_stop = False
        self.val_loss_min = float('inf')

    def __call__(self, val_loss, model):
        score = -val_loss

        if self.best_score is None:
            self.best_score = score
            self.save_checkpoint(val_loss, model)
        elif score < self.best_score + self.delta:
            self.counter += 1
            if self.verbose:
                print(f'EarlyStopping counter: {self.counter} out of {self.patience}')
            if self.counter >= self.patience:
                self.early_stop = True
        else:
            self.best_score = score
            self.save_checkpoint(val_loss, model)
            self.counter = 0

    def save_checkpoint(self, val_loss, model):
        if self.verbose:
            print(f'Validation loss decreased ({self.val_loss_min:.6f} --> {val_loss:.6f}).  Saving model ...')
        torch.save(model.state_dict(), self.path)
        self.val_loss_min = val_loss


def weights_init(m):
    if isinstance(m, nn.Conv2d) or isinstance(m, nn.Linear):
        init.xavier_uniform_(m.weight)
        if m.bias is not None:
            init.constant_(m.bias, 0)

